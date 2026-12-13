param([string]$Base = "http://127.0.0.1:5000/api")

function Login($email) {
  $pw = Read-Host "Password for $email" -AsSecureString
  $plain = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($pw))
  $b = @{email=$email; password=$plain} | ConvertTo-Json
  $t = (Invoke-RestMethod -Method Post -Uri "$Base/auth/login" -Body $b -ContentType "application/json").access_token
  @{Authorization = "Bearer $t"}
}
function Cache($url, $h) { (Invoke-WebRequest -Uri $url -Headers $h -UseBasicParsing).Headers["X-Cache"] }
function Call($m, $u, $h, $b = $null) {
  try {
    if ($b) { Invoke-RestMethod -Method $m -Uri $u -Headers $h -Body ($b | ConvertTo-Json) -ContentType "application/json" }
    else { Invoke-RestMethod -Method $m -Uri $u -Headers $h }
  } catch { "HTTP $($_.Exception.Response.StatusCode.value__): $($_.ErrorDetails.Message)" }
}

$e1 = Login "emp1@example.com"
$e2 = Login "emp2@example.com"
$ad = Login "admin@example.com"

Write-Host "`n== CACHE: read, read, mutate, read ==" -ForegroundColor Cyan
"1st read      : " + (Cache "$Base/leaves" $e1)
"2nd read      : " + (Cache "$Base/leaves" $e1)
$created = Call POST "$Base/leaves" $e1 @{leave_type="Casual"; start_date="2026-12-28"; end_date="2026-12-29"; reason="Demo request"}
$id = $created.leave.id
"after create  : " + (Cache "$Base/leaves" $e1)
"read again    : " + (Cache "$Base/leaves" $e1)
"other user    : " + (Cache "$Base/leaves" $e2)

Write-Host "`n== OWNERSHIP / ROLES ==" -ForegroundColor Cyan
Write-Host "Employee 2 reads Employee 1's request (expect 404)"
Call GET "$Base/leaves/$id" $e2
Write-Host "Employee 2 edits it (expect 404)"
Call PATCH "$Base/leaves/$id" $e2 @{reason="hack"}
Write-Host "Employee 1 approves own request (expect 403)"
Call PATCH "$Base/leaves/$id/decision" $e1 @{status="Approved"}
Write-Host "Employee 1 injects status on update (expect 400)"
Call PATCH "$Base/leaves/$id" $e1 @{status="Approved"}

Write-Host "`n== ADMIN DECISION ==" -ForegroundColor Cyan
Write-Host "Admin approves (expect 200)"
(Call PATCH "$Base/leaves/$id/decision" $ad @{status="Approved"; admin_comment="Demo"}).leave | Format-List status, admin_comment
"cache after decision : " + (Cache "$Base/leaves" $e1)
Write-Host "Admin decides again (expect 400)"
Call PATCH "$Base/leaves/$id/decision" $ad @{status="Rejected"}