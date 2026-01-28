param(
  [Parameter(Mandatory = $true)]
  [string]$ResourceGroup,
  [Parameter(Mandatory = $true)]
  [string]$AppName,
  [Parameter(Mandatory = $true)]
  [string]$Location,
  [string]$PlanName = "plan-$AppName",
  [string]$Runtime = "PYTHON:3.11",
  [string]$Sku = "B1",
  [string]$ZipPath = "deploy.zip"
)

$ErrorActionPreference = "Stop"


Write-Host "Creating resource group..."
az group create --name $ResourceGroup --location $Location | Out-Null

Write-Host "Creating App Service plan..."
az appservice plan create --name $PlanName --resource-group $ResourceGroup --sku $Sku --is-linux | Out-Null

Write-Host "Creating Web App..."
az webapp create --resource-group $ResourceGroup --plan $PlanName --name $AppName --runtime "$Runtime" | Out-Null

Write-Host "Configuring environment variables..."
$existingSettings = az webapp config appsettings list --resource-group $ResourceGroup --name $AppName | ConvertFrom-Json
$existingNames = @()
if ($existingSettings) {
  $existingNames = $existingSettings | ForEach-Object { $_.name }
}

$settingsToSet = @(
  "SCM_DO_BUILD_DURING_DEPLOYMENT=1",
  "ENABLE_ORYX_BUILD=1",
  "PYTHON_ENABLE_VENV=1",
  "WEBSITE_ENABLE_STORAGE=1"
)

# Generate or preserve SESSION_SECRET_KEY
if (-not ($existingNames -contains "SESSION_SECRET_KEY")) {
  $bytes = New-Object Byte[] 32
  [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
  $sessionSecret = [Convert]::ToBase64String($bytes)
  $settingsToSet += "SESSION_SECRET_KEY=$sessionSecret"
  Write-Host "Generated new SESSION_SECRET_KEY"
} else {
  Write-Host "SESSION_SECRET_KEY already set; leaving existing value."
}

az webapp config appsettings set --resource-group $ResourceGroup --name $AppName --settings $settingsToSet | Out-Null

Write-Host "Configuring startup command..."
az webapp config set --resource-group $ResourceGroup --name $AppName --startup-file "startup.sh" | Out-Null

Write-Host "Preparing deployment package..."
if (Test-Path $ZipPath) { Remove-Item $ZipPath -Force }
Compress-Archive -Path endurance_metrics,requirements.txt,startup.sh -DestinationPath $ZipPath

Write-Host "Deploying zip package..."
az webapp deploy source config-zip --resource-group $ResourceGroup --name $AppName --src $ZipPath | Out-Null

Write-Host "Deployment complete."
$hostName = az webapp show --resource-group $ResourceGroup --name $AppName --query "defaultHostName" -o tsv
Write-Host "Browse: https://$hostName"
