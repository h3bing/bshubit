$ErrorActionPreference = 'Continue'
Set-Location E:\bshubit
$names = @('gui_fontset','gui_render_headless','gui_interact_graded','gui_layout','gui_text_layout','gui_render_theme','gui_widget_shape','gui_frame_tree','gui_icon','gui_theme','gui_text_wrap','gui_svg','gui_backend_rgb','gui_fontset_draw')
foreach($t in $names){
  $case = "tests/cases/$t.bs"
  $exp  = "tests/expected/$t.out"
  if(-not (Test-Path $case)){ Write-Host ($t.PadRight(22)+' MISSING_CASE'); continue }
  $out = & ./bin/bshost.exe $case --run --quiet 2>$null
  $code = $LASTEXITCODE
  if(Test-Path $exp){
    $a = ($out -split "`n") | Where-Object { $_ -ne '' }
    $b = (Get-Content $exp) | Where-Object { $_ -ne '' }
    $diff = Compare-Object $a $b
    $status = if($null -eq $diff){'MATCH'}else{"DIFF"}
  } else { $status='NO_EXP' }
  Write-Host (($t.PadRight(22)) + ' rc=' + $code + '  ' + $status)
}
