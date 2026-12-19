# Reproducible, resumable user-space setup. Run in PowerShell 7.
param([switch]$Startup,[switch]$Launch,[switch]$Nemotron)
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
function Check-Native { if($LASTEXITCODE -ne 0){throw "Command failed: $LASTEXITCODE"} }
if(-not (Get-Command uv -ErrorAction SilentlyContinue)){throw 'Install uv first: winget install astral-sh.uv'}
if(-not (Test-Path .venv\Scripts\python.exe)){uv venv --python 3.12 .venv; Check-Native}
uv pip install --python .venv\Scripts\python.exe -r requirements.txt; Check-Native
New-Item -ItemType Directory -Force models,downloads,whisper | Out-Null
function Fetch($Url,$File,$Size=0){
    if((Test-Path $File) -and ($Size -eq 0 -or (Get-Item $File).Length -eq $Size)){return}
    $part="$File.part"
    for($i=0;$i -lt 6;$i++){
        curl.exe --fail --location --connect-timeout 15 --speed-limit 1024 --speed-time 45 --max-time 1800 --retry 2 --retry-delay 2 --continue-at - --output $part $Url
        if($LASTEXITCODE -eq 0){
            if($Size -gt 0 -and (Get-Item $part).Length -ne $Size){throw "Unexpected size: $part"}
            Move-Item -Force $part $File;return
        }
        if($LASTEXITCODE -eq 33){throw "Server rejected resume for $part; inspect the partial file before retrying."}
    }
    throw "Download incomplete; preserved $part. Rerun setup."
}
if(-not (Get-ChildItem whisper -Recurse -Filter whisper-server.exe)){
    $release=Invoke-RestMethod 'https://api.github.com/repos/ggml-org/whisper.cpp/releases/tags/v1.9.6' -TimeoutSec 30
    $asset=$release.assets | Where-Object name -eq 'whisper-bin-x64.zip' | Select-Object -First 1
    if(-not $asset){throw 'Whisper x64 CPU release asset not found; install whisper-server.exe and its DLLs in whisper\.'}
    Fetch $asset.browser_download_url 'downloads\whisper.zip' $asset.size
    Expand-Archive downloads\whisper.zip whisper -Force
}
$hf='https://huggingface.co/ggerganov/whisper.cpp/resolve/main/'
Fetch ($hf+'ggml-base-q5_1.bin') 'models\ggml-base-q5_1.bin' 59707625
Fetch ($hf+'ggml-large-v3-turbo-q5_0.bin') 'models\ggml-large-v3-turbo-q5_0.bin' 574041195
Fetch ($hf+'ggml-large-v3-q5_0.bin') 'models\ggml-large-v3-q5_0.bin' 1081140203
$kws='https://huggingface.co/jguerrisi/sherpa-onnx-kws-zipformer-fr-3M-2026-08-08/resolve/main/'
New-Item -ItemType Directory -Force models\kws-fr | Out-Null
Fetch ($kws+'encoder-epoch-20-avg-2-chunk-16-left-64.int8.onnx') 'models\kws-fr\encoder-epoch-20-avg-2-chunk-16-left-64.int8.onnx' 4609401
Fetch ($kws+'decoder-epoch-20-avg-2-chunk-16-left-64.onnx') 'models\kws-fr\decoder-epoch-20-avg-2-chunk-16-left-64.onnx' 1063189
Fetch ($kws+'joiner-epoch-20-avg-2-chunk-16-left-64.int8.onnx') 'models\kws-fr\joiner-epoch-20-avg-2-chunk-16-left-64.int8.onnx' 163417
Fetch ($kws+'tokens.txt') 'models\kws-fr\tokens.txt' 4983
Fetch ($kws+'bpe.model') 'models\kws-fr\bpe.model' 247312
if(-not (Test-Path 'models\vosk-model-small-fr-0.22\am\final.mdl')){
    Fetch 'https://alphacephei.com/vosk/models/vosk-model-small-fr-0.22.zip' 'downloads\vosk-model-small-fr-0.22.zip' 42233323
    Expand-Archive -LiteralPath 'downloads\vosk-model-small-fr-0.22.zip' -DestinationPath models -Force
}
$voice='https://huggingface.co/rhasspy/piper-voices/resolve/main/fr/fr_FR/tom/medium/'
Fetch ($voice+'fr_FR-tom-medium.onnx') 'models\fr_FR-tom-medium.onnx' 63511038
Fetch ($voice+'fr_FR-tom-medium.onnx.json') 'models\fr_FR-tom-medium.onnx.json' 4959
$voiceEN='https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/ryan/medium/'
Fetch ($voiceEN+'en_US-ryan-medium.onnx') 'models\en_US-ryan-medium.onnx' 63221984
Fetch ($voiceEN+'en_US-ryan-medium.onnx.json') 'models\en_US-ryan-medium.onnx.json' 6382
$voicePT='https://huggingface.co/rhasspy/piper-voices/resolve/main/pt/pt_PT/tug%C3%A3o/medium/'
Fetch ($voicePT+'pt_PT-tug%C3%A3o-medium.onnx') 'models\pt_PT-tugao-medium.onnx' 63221984
Fetch ($voicePT+'pt_PT-tug%C3%A3o-medium.onnx.json') 'models\pt_PT-tugao-medium.onnx.json' 6280
if($Nemotron){
    $model='sherpa-onnx-nemotron-3.5-asr-streaming-0.6b-560ms-int8-2026-06-11'
    & .\.venv\Scripts\python.exe -c "from nemotron_stt import model_available; import sys; sys.exit(0 if model_available('models') else 1)"
    if($LASTEXITCODE -ne 0){
        $archive="downloads\$model.tar.bz2"
        Fetch "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/$model.tar.bz2" $archive 475271763
        tar.exe -xjf $archive -C models; Check-Native
        & .\.venv\Scripts\python.exe -c "from nemotron_stt import model_available; import sys; sys.exit(0 if model_available('models') else 1)"; Check-Native
    }
}
& .\.venv\Scripts\python.exe -m unittest -v test_voice; Check-Native
& .\install-gateway.ps1
if($Startup){& .\install-startup.ps1}
if($Launch){& .\start.cmd}
