param([string]$pdf,[string]$outdir,[int]$width=4000)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | ? { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
$asTaskA = ([System.WindowsRuntimeSystemExtensions].GetMethods() | ? { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction' })[0]
function Await($op,$t){ $m=$asTask.MakeGenericMethod($t); $task=$m.Invoke($null,@($op)); $task.Wait(); $task.Result }
function AwaitA($op){ $task=$asTaskA.Invoke($null,@($op)); $task.Wait() }
[Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime] | Out-Null
[Windows.Data.Pdf.PdfDocument,Windows.Data.Pdf,ContentType=WindowsRuntime] | Out-Null
[Windows.Storage.Streams.InMemoryRandomAccessStream,Windows.Storage.Streams,ContentType=WindowsRuntime] | Out-Null
$f=Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($pdf)) ([Windows.Storage.StorageFile])
$doc=Await ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($f)) ([Windows.Data.Pdf.PdfDocument])
New-Item -ItemType Directory -Force -Path $outdir | Out-Null
$folder=Await ([Windows.Storage.StorageFolder]::GetFolderFromPathAsync($outdir)) ([Windows.Storage.StorageFolder])
for($i=0;$i -lt $doc.PageCount;$i++){
  $p=$doc.GetPage($i)
  $o=New-Object Windows.Data.Pdf.PdfPageRenderOptions
  if($p.Size.Width -gt $p.Size.Height){ $o.DestinationWidth=[uint32][math]::Round($width*1.4142) } else { $o.DestinationWidth=[uint32]$width }
  $name=('p{0:D2}.png' -f ($i+1))
  $sf=Await ($folder.CreateFileAsync($name,[Windows.Storage.CreationCollisionOption]::ReplaceExisting)) ([Windows.Storage.StorageFile])
  $st=Await ($sf.OpenAsync([Windows.Storage.FileAccessMode]::ReadWrite)) ([Windows.Storage.Streams.IRandomAccessStream])
  AwaitA ($p.RenderToStreamAsync($st,$o))
  $st.Dispose()
  "$name $($p.Size.Width)x$($p.Size.Height)"
}
