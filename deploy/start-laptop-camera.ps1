# Start the AMB82 reader on the same Windows laptop as the browser.
param(
    [Parameter(Mandatory)][uri]$CameraUrl,
    [string]$MediaMtx = 'mediamtx.exe'
)
$ErrorActionPreference = 'Stop'
if (-not $CameraUrl.IsAbsoluteUri -or $CameraUrl.Scheme -ne 'rtsp') {
    throw 'CameraUrl must be an absolute rtsp:// address for the AMB82.'
}
$config = Join-Path $PSScriptRoot '../src/mbot_ranger_teleop/config/mediamtx.yml'
$settings = @{
    MTX_PATHS_AMB82_SOURCE = $CameraUrl.AbsoluteUri
    MTX_WEBRTCADDRESS = '127.0.0.1:8889'
    MTX_HLSADDRESS = '127.0.0.1:8888'
    MTX_WEBRTCLOCALUDPADDRESS = '127.0.0.1:8189'
    MTX_WEBRTCADDITIONALHOSTS = '127.0.0.1'
    MTX_RTMP = 'no'
    MTX_SRT = 'no'
}
$previous = @{}
try {
    foreach ($key in $settings.Keys) {
        $previous[$key] = [Environment]::GetEnvironmentVariable($key)
        [Environment]::SetEnvironmentVariable($key, $settings[$key])
    }
    & $MediaMtx $config
    if ($LASTEXITCODE -ne 0) { throw "MediaMTX exited with code $LASTEXITCODE." }
} finally {
    foreach ($key in $previous.Keys) {
        [Environment]::SetEnvironmentVariable($key, $previous[$key])
    }
}
