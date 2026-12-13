param(
    [string]$Runs = 'Docs/experiments/results/fixed-02/runs.json',
    [string]$Output = 'Docs/experiments/results/client-contract-02.json',
    [string]$UnityData = 'C:/Program Files/Unity/Hub/Editor/6000.3.10f1/Editor/Data'
)
$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$inputFile = Join-Path $repoRoot $Runs
$outputFile = Join-Path $repoRoot $Output
if (Test-Path -LiteralPath $outputFile) { throw 'Choose a fresh output file.' }
$binaryDir = Join-Path $repoRoot '.venv/client-contract'
New-Item -ItemType Directory -Force -Path $binaryDir | Out-Null
$mono = Join-Path $UnityData 'MonoBleedingEdge/bin/mono.exe'
$compiler = Join-Path $UnityData 'MonoBleedingEdge/lib/mono/4.5/csc.exe'
$jsonAssembly = Join-Path $UnityData 'Managed/Newtonsoft.Json.dll'
$netstandard = Join-Path $UnityData 'MonoBleedingEdge/lib/mono/4.5/Facades/netstandard.dll'
$firebaseAssembly = Join-Path $repoRoot 'Unity/Assets/Firebase/Plugins/Firebase.Firestore.dll'
$program = Join-Path $binaryDir 'ClientContractCheck.exe'
$sources = @(
    (Join-Path $PSScriptRoot 'ClientContractCheck.cs'),
    (Join-Path $repoRoot 'Unity/Assets/02_Scripts/Firebase/CRUD/Quest.cs'),
    (Join-Path $repoRoot 'Unity/Assets/02_Scripts/Firebase/CRUD/RoomObject.cs')
)
& $mono $compiler /nologo /target:exe "/out:$program" "/reference:$netstandard" "/reference:$jsonAssembly" "/reference:$firebaseAssembly" $sources
if ($LASTEXITCODE -ne 0) { throw "C# compilation failed: $LASTEXITCODE" }
Copy-Item -LiteralPath $jsonAssembly -Destination $binaryDir
Copy-Item -LiteralPath $firebaseAssembly -Destination $binaryDir
Copy-Item -LiteralPath (Join-Path $repoRoot 'Unity/Assets/Firebase/Plugins/Firebase.App.dll') -Destination $binaryDir
& $mono $program $inputFile $outputFile $repoRoot
if ($LASTEXITCODE -ne 0) { throw "Client contract verification failed: $LASTEXITCODE" }
