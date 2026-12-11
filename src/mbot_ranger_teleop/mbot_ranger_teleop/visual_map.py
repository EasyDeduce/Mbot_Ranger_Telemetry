"""Bounded sparse monocular map. Poses transform map coordinates into the camera."""
import cv2
import numpy as np


class VisualMap:
    def __init__(self, K, distortion):
        self.K = K
        self.distortion = distortion
        self.orb = cv2.ORB_create(nfeatures=800)
        self.matcher = cv2.BFMatcher(cv2.NORM_HAMMING)
        self.anchor = None
        self.points = np.empty((0, 3), np.float32)
        self.codes = np.empty((0, 32), np.uint8)
        self.path = []

    def matches(self, query, train):
        # Keep a single distinctive observation of each target feature.
        pairs = {}
        for neighbors in self.matcher.knnMatch(query, train, k=2):
            if len(neighbors) != 2:
                continue
            best, other = neighbors
            if best.distance < 0.75 * other.distance:
                prev = pairs.get(best.trainIdx)
                if prev is None or prev.distance > best.distance:
                    pairs[best.trainIdx] = best
        return list(pairs.values())

    def grow(self, a, b, pose, codes):
        old_pose = self.anchor[2]
        homogeneous = cv2.triangulatePoints(self.K @ old_pose, self.K @ pose, a.T, b.T)
        valid = abs(homogeneous[3]) > 1e-7
        xyz = (homogeneous[:3, valid] / homogeneous[3, valid]).T
        mask = np.ones(len(xyz), bool)
        rays = []
        for projection, observations in ((old_pose, a), (pose, b)):
            camera = xyz @ projection[:, :3].T + projection[:, 3]
            mask &= camera[:, 2] > 0.01
            pixels = camera @ self.K.T
            predicted = pixels[:, :2] / np.maximum(pixels[:, 2:], 1e-7)
            mask &= np.linalg.norm(predicted - observations[valid], axis=1) < 2
            ray = xyz + projection[:, :3].T @ projection[:, 3]
            rays.append(ray / np.maximum(np.linalg.norm(ray, axis=1, keepdims=True), 1e-7))
        mask &= (rays[0] * rays[1]).sum(axis=1) < np.cos(np.deg2rad(1.5))
        keep = np.flatnonzero(mask)[:max(0, 2400 - len(self.points))]
        self.points = np.concatenate((self.points, xyz[keep].astype(np.float32)))
        self.codes = np.concatenate((self.codes, codes[valid][keep]))
        return len(keep)

    def update(self, gray):
        features, codes = self.orb.detectAndCompute(gray, None)
        if codes is None or len(codes) < 20:
            return "Too few features", 0
        pixels = np.float32([key.pt for key in features]).reshape(-1, 1, 2)
        uv = cv2.undistortPoints(pixels, self.K, self.distortion, P=self.K).reshape(-1, 2)
        if self.anchor is None:
            self.anchor = uv, codes, np.eye(3, 4)
            return "Move sideways to initialize", 0
        if not len(self.points):
            matches = self.matches(codes, self.anchor[1])
            if len(matches) < 20:
                self.anchor = uv, codes, np.eye(3, 4)
                return "Finding a new starting view", 0
            a = self.anchor[0][[m.trainIdx for m in matches]]
            idx = np.array([m.queryIdx for m in matches])
            b = uv[idx]
            E, mask = cv2.findEssentialMat(a, b, self.K, method=cv2.RANSAC, threshold=1.2)
            if E is None or E.shape != (3, 3):
                return "Waiting for parallax", 0
            count, R, t, mask = cv2.recoverPose(E, a, b, self.K, mask=mask)
            pose = np.column_stack((R, t))
            use = mask.ravel() != 0
            if count < 20 or self.grow(a[use], b[use], pose, codes[idx[use]]) < 16:
                self.points = self.points[:0]
                self.codes = self.codes[:0]
                return "Move sideways to initialize", 0
            self.path.append([0, 0])
            self.anchor = uv, codes, pose
        else:
            matches = self.matches(codes, self.codes)
            if len(matches) < 10:
                return "Lost tracking · revisit mapped features", 0
            idx = [m.queryIdx for m in matches]
            ok, rotation, t, inliers = cv2.solvePnPRansac(
                self.points[[m.trainIdx for m in matches]], uv[idx], self.K, None,
                reprojectionError=2.5, flags=cv2.SOLVEPNP_EPNP)
            if not ok or inliers is None or len(inliers) < max(10, len(matches) * 0.35):
                return "Lost tracking · revisit mapped features", 0
            count = len(inliers)
            pose = np.column_stack((cv2.Rodrigues(rotation)[0], t))
            # Retain the last keyframe until there is baseline for new landmarks.
            center = -pose[:, :3].T @ pose[:, 3]
            old = self.anchor[2]
            if np.linalg.norm(center + old[:, :3].T @ old[:, 3]) > 0.25:
                known = set(idx)
                new = [m for m in self.matches(codes, self.anchor[1]) if m.queryIdx not in known]
                if new:
                    new_idx = [m.queryIdx for m in new]
                    self.grow(self.anchor[0][[m.trainIdx for m in new]], uv[new_idx], pose, codes[new_idx])
                self.anchor = uv, codes, pose
        center = -pose[:, :3].T @ pose[:, 3]
        self.path.append(center[[0, 2]].round(3).tolist())
        self.path = self.path[-600:]
        return "Tracking", int(count)
