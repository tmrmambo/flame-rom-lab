$root = 'C:\Users\mujica\flame-lab\jadx_src'
$pat = 'checkSignatures\(|SIGNATURE_MATCH|areSignaturesMatch|hasSigningCertificate\(|isSignedWithPlatform|getSigningInfo\(|signatures\[0\]'
$skip = '\\(androidx|kotlin|kotlinx|com\\google|com\\airbnb|okhttp3|okio|org\\|io\\|miuix|com\\bumptech|retrofit2|com\\squareup)\\'
$res = Get-ChildItem $root -Recurse -Filter *.java | Where-Object { $_.FullName -notmatch $skip } | Select-String -Pattern $pat -ErrorAction SilentlyContinue
$by = $res | Group-Object { ($_.Path.Substring($root.Length+1) -split '\\')[0] }
"total hits: " + $res.Count
$by | Sort-Object Count -Descending | ForEach-Object { "{0,-48} {1}" -f $_.Name, $_.Count }
"---- sample lines (excluding services/miui-services/miui-framework already known)"
$res | Where-Object { $_.Path -notmatch '\\(services|miui-services|miui-framework)\\' } | Select-Object -First 45 | ForEach-Object { $_.Path.Substring($root.Length+1).Replace('\sources\','  ') + ':' + $_.LineNumber + ': ' + $_.Line.Trim().Substring(0,[Math]::Min(140,$_.Line.Trim().Length)) }
