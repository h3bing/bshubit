# tests/run.ps1 — Windows 原生测试驱动器（run.sh 的逐条对齐版，2026-11-22 §322）
#
# 定位（Windows 适配的大背景）：本仓产物（bshost/bslsp/bsagent/bsclientgui/
# gui_demo_tabs）自 2026-11 起全部是 Windows PE（mingw gcc 编译），运行时平台
# 语义（hub_platform 探针、.windows.out 平台金标 §291、proc_run 的 cmd 腿）
# 也已在案 —— 唯独**驱动器**还是 bash（run.sh），靠 WSL / Git Bash 驱动
# Windows exe 跑测试。本文件把它原生化：PowerShell 5.1 起可直接跑，
# 不依赖 WSL、Git Bash 或任何 POSIX 仿真层。
#
# **对齐纪律**：输出格式与 run.sh **逐字对齐**（FAIL/PASS=/FAILED:/SKIPPED=/
# SCOPE= 各行），两份驱动器跑同一族的读数可以直接 diff —— 谁多了谁少了
# 一案、谁红谁绿，当场可见。判据也按 run.sh 的口径逐条移植，差异只允许
# 出现在实现层（见下面各节★注）。
#
# Usage: powershell -File tests\run.ps1 [filter]
#        filter 默认是**子串**；写成 `=精确名` 则只匹配那一案（与 run.sh §277 同格）。
#        例：powershell -File tests\run.ps1            # 全量
#            powershell -File tests\run.ps1 gui_fontset # 子串
#            powershell -File tests\run.ps1 =gzip_roundtrip # 精确名
param(
    [string]$Filter = "",
    [string]$Bscc = "bin\bshost",     # 主力编译器；-Bscc bin\bscc 可切回 C 引导器做差分
    [int]$CaseTimeout = 400,          # 单案超时秒数（与 run.sh CASE_TIMEOUT 同值，理由见 run.sh 头注）
    [switch]$TempRedirect             # 拦截期绕行：把 TEMP/TMP 指向仓库 .temp\（放行后裸跑不需要，见头注「临时绕行」）
)
$ErrorActionPreference = "Continue"

# ---- 崩溃静默进读数（2026-11-22 全量首跑加）----
# 某案若有非法内存访问，Windows 默认会弹 WER「已停止工作」对话框 —— 量具跑全量时
# 弹窗打断人、读数里却什么都没有。SEM_NOGPFAULTERRORBOX(0x2) 让本进程树（cmd →
# bshost → 孙进程）崩溃**不弹窗**、直接退出：退出码（-1073741819 = 0xC0000005）
# 就是读数。这是量具行为不是掩错 —— 崩溃案照样红、照样进 FAILED 名单。
# 注意：error mode 由子进程继承，加这一段要在任何子进程启动**之前**。
Add-Type -Namespace Win32 -Name ErrMode -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetErrorMode(uint uMode);' -ErrorAction SilentlyContinue
[void][Win32.ErrMode]::SetErrorMode(2)

# ---- 定位到仓库根（run.sh: cd "$(dirname "$0")/.."）----
$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $repoRoot

# ---- 平台探针（run.sh L76-77 的逐条对齐）----
# 金标按「被测运行时」的平台走，不按驱动器的平台走 —— 驱动器原生化之后这一
# 语义**变了值**：过去 bash 在 WSL 里（uname=Linux）驱动 Windows PE，探针判
# 的是被测 exe（恒 windows）；现在驱动器自己也是 Windows，**两边终于同台**。
# 探针失败（空串/异常）按 unix 处理，不让量具把回归网打穿（§291 原句）。
$platform = "unix"
$bsccFull = (Resolve-Path -LiteralPath $Bscc).Path
try {
    $probeRaw = cmd /c "`"$bsccFull`" tests\data\platform_probe.bs --run --quiet 2>nul"
    if ("$probeRaw".Trim() -eq "windows") { $platform = "windows" }
} catch { $platform = "unix" }

# ---- 单案输出临时文件（run.sh 用 mktemp /tmp —— Windows 原生改用工作区 .temp，
# 兼顾「E:\tmp / %TEMP% 被安全软件拦」的现状：仓库内写不受拦，§320 探针矩阵实锤）----
$tempDir = Join-Path $repoRoot ".temp"
if (-not (Test-Path -LiteralPath $tempDir)) { New-Item -ItemType Directory -Path $tempDir -Force | Out-Null }

# ---- 拦截期绕行（★临时，放行后裸跑）----
# §320 实锤：QQPCRTP 按进程哈希信誉拦 %TEMP% 写 / 证书库读 —— 集成案（proc_capture
# 等）在案内部读 TEMP 环境变量落盘，被拦即红。run.sh 的绕行是 export TEMP="Y:/tmp"
# （subst 盘符），run.ps1 的原生等价：进程内把 TEMP/TMP 指向仓库 .temp\ ——
# 无 MSYS 转换坑，前缀 E:\bshubit 在放行面内（§320 探针矩阵）。**这是临时态**：
# 信任区加好后裸跑（不带本参数）即为目标形态，本参数留在档里只作历史账。
if ($TempRedirect) {
    $env:TEMP = $tempDir
    $env:TMP = $tempDir
}

$pass = 0; $fail = 0; $scope = 0
$failed = @(); $skipped = @()

# 扫描目录与 run.sh L87 同序：cases → L1 → L2 → L3 → plans
$sources = @(Get-ChildItem -Path "tests\cases\*.bs","tests\L1\*.bs","tests\L2\*.bs","tests\L3\*.bs","plans\*.bs" -File -ErrorAction SilentlyContinue | ForEach-Object { $_.FullName })

foreach ($src in $sources) {
    $name = [System.IO.Path]::GetFileNameWithoutExtension($src)
    # ---- filter（run.sh L89-95：=精确名 / 子串）----
    if ($Filter -ne "") {
        if ($Filter.StartsWith("=")) {
            if ($name -ne $Filter.Substring(1)) { continue }
        } elseif (-not $name.Contains($Filter)) {
            continue
        }
    }
    # ---- 平台金标回落（run.sh L96-101）----
    $expected = "tests\expected\$name.out"
    if ($platform -ne "unix" -and (Test-Path -LiteralPath "tests\expected\$name.$platform.out")) {
        $expected = "tests\expected\$name.$platform.out"
    }
    $scope = $scope + 1

    # ---- 平台边界跳过（run.sh L115-127：Windows 上起不来 POSIX 对面的卷，逐个点名）----
    if ($platform -ne "unix") {
        $posixSrv = @("tls_net_con","ftp_tls","imap_tls","jsonrpc_tls","mqtt_tls","mqtt_read",
                      "net_pipe_tls","net_pipe_sendrecv","net_pipe_implicit_tls","pop3_tls",
                      "redis_tls","smtp_tls","sse_tls")
        if ($posixSrv -contains $name) {
            $skipped += "$name (平台：$platform 上起不来 POSIX openssl 服务端当对面)"; continue
        }
        if ($name -eq "ssh_transport") {
            $skipped += "$name (平台：$platform 上起不来 python3 的 ssh 服务端)"; continue
        }
        if ($name -eq "symlink_fence") {
            $skipped += "$name (平台：$platform 上建不了 POSIX 符号链接)"; continue
        }
    }

    # ---- 无金标：按 run.sh L138-175 的分类逐条点名，**不许静默跳过**（§77.2）----
    if (-not (Test-Path -LiteralPath $expected)) {
        if ($name -eq "compile_pipe_drv" -or $name -eq "pipe_exe_tool") {
            $skipped += "$name (驱动件：要 env 喂输入，裸跑只回用法)"
        } elseif ($name -eq "field_fnptr_repro") {
            $skipped += "$name (复现件：设计成固定 exit 42)"
        } elseif ($name -eq "doc_state_probe2") {
            $skipped += "$name (非确定：印地址，ASLR)"
        } elseif ($name -eq "tls_ossl") {
            $skipped += "$name (外部依赖：拿系统 openssl 的 s_server 当对面)"
        } elseif ($name -like "*_probe" -or $name -like "net_*_realtime" -or $name -like "net_*_debug" -or $name -like "net_dns_debug*" -or $name -eq "agent_bench_live" -or $name -eq "net_udp_raw" -or $name -eq "net_udp_send") {
            $skipped += "$name (探针/活服务)"
        } else {
            $skipped += "$name (**欠金标文件**)"
        }
        continue
    }

    # ---- .args 附加参数（run.sh L178）----
    $extra = @()
    $argsFile = "tests\cases\$name.args"
    if (Test-Path -LiteralPath $argsFile) {
        $extra = @(Get-Content -LiteralPath $argsFile -ErrorAction SilentlyContinue | Where-Object { $_ -ne "" })
    }

    # ---- 单案执行（★实现层差异的集中地，语义对齐 run.sh L187）----
    # run.sh: cross_pg_timeout 400 bshost src --run --quiet $extra >out 2>&1
    # （2026-12-14 起 run.sh 改用进程组级杀，见 tests/lib/cross_timeouts.sh）
    # ① 合并重定向：cmd /c 内层 `>file 2>&1`（流交错语义与 bash 同）；
    # ② 超时兜底：GNU timeout 无 Windows 原生等价 —— Start-Process + WaitForExit(ms)
    #    + taskkill /T /F（杀**进程树**：活服务案的后代不孤儿化，对应 run.sh §161 的
    #    「孙进程攥管道写端」教训）；超时退出码对齐 GNU timeout 的 124。
    # ③ 临时文件落在仓库 .temp\（§320：%TEMP% 写被安全软件拦，仓库内写放行）。
    $out = Join-Path $tempDir ("bsrun_" + [System.IO.Path]::GetRandomFileName() + ".txt")
    $inner = "`"$bsccFull`" `"$src`" --run --quiet"
    if ($extra.Count -gt 0) { $inner = $inner + " " + ($extra -join " ") }
    $inner = $inner + " > `"$out`" 2>&1"

    $cmdProc = Start-Process -FilePath "cmd.exe" -ArgumentList "/d /s /c `"$inner`"" -WindowStyle Hidden -PassThru
    $timedOut = $false
    if (-not $cmdProc.WaitForExit($CaseTimeout * 1000)) {
        $timedOut = $true
        taskkill.exe /PID $cmdProc.Id /T /F 2>$null | Out-Null
        try { $cmdProc.WaitForExit(5000) | Out-Null } catch {}
    }
    $ec = 0
    if ($timedOut) { $ec = 124 } else { $ec = $cmdProc.ExitCode }

    if ($ec -ne 0) {
        $fail = $fail + 1
        $failed += "$name (exit $ec)"
        if ($ec -eq 124) {
            $failed += "$name (超时 ${CaseTimeout}s —— 单案跑一遍再判；并行时大概率是被占)"
        }
        Write-Output "FAIL ${name}: $Bscc exit $ec"
        Get-Content -LiteralPath $out -TotalCount 5 -ErrorAction SilentlyContinue | ForEach-Object { Write-Output "    $_" }
        Remove-Item -LiteralPath $out -Force -ErrorAction SilentlyContinue
        continue
    }

    # ---- 判据（run.sh L202 的语义对齐）----
    # bash 的 `[ "$a" = "$b" ]` 作用在 $(cat) 之上 —— **尾随换行不敏感**的整串比较。
    # PowerShell 直接对齐这一语义：ReadAllText + TrimEnd 换行（\r\n 与 \n 都吞，
    # 与 bash $() 只吞 \n、CRLF 会留 \r 的差异相比，这里**更严一格**；
    # 若某案因此红，属真账 —— 按 §77 纪律查尾换行而不是放宽判据）。
    # ★读回带重试（§384）：案的子进程（bash 工具的 cmd / python 裁判）**继承
    #   stdout 句柄**，bshost 退出后 straggler 还攥着输出文件几秒 —— 直接
    #   ReadAllText 会撞「正由另一进程使用」，PS 非终止异常后 $actualText 为
    #   null 继续执行，把全绿案判成 output mismatch（第三轮 agent_host 实录）。
    #   5 秒内重试； straggler 迟早退出，句柄随之释放。
    $actualText = $null
    for ($try = 0; $try -lt 20; $try++) {
        try { $actualText = [System.IO.File]::ReadAllText($out); break } catch { Start-Sleep -Milliseconds 250 }
    }
    if ($null -eq $actualText) { throw "案输出 $out 5 秒后仍被 straggler 占用" }
    $actualText = $actualText.TrimEnd("`r", "`n")
    $wantText = [System.IO.File]::ReadAllText((Join-Path $repoRoot $expected))
    $wantText = $wantText.TrimEnd("`r", "`n")
    Remove-Item -LiteralPath $out -Force -ErrorAction SilentlyContinue

    if ($actualText -ceq $wantText) {
        $pass = $pass + 1
    } else {
        $fail = $fail + 1
        $failed += "$name (output mismatch)"
        Write-Output "FAIL ${name}: output mismatch"
        $wantLines = $wantText -split "`n" | Select-Object -First 3
        $gotLines = $actualText -split "`n" | Select-Object -First 3
        Write-Output ("  want: " + (($wantLines -join "|")))
        Write-Output ("  got:  " + (($gotLines -join "|")))
    }
}

# ---- 收尾三行（run.sh L211-239 逐字对齐，含守恒行 §283）----
Write-Output "============================="
Write-Output "PASS=$pass FAIL=$fail"
if ($failed.Count -gt 0) { $failed | ForEach-Object { Write-Output "FAILED: $_" } }
if ($skipped.Count -gt 0) {
    $owe = @(); $probe = @()
    foreach ($s in $skipped) {
        if ($s.Contains("**欠金标文件**")) { $owe += $s } else { $probe += $s }
    }
    Write-Output "SKIPPED=$($skipped.Count)（探针/活服务 $($probe.Count)，欠金标 $($owe.Count)）"
    if ($owe.Count -gt 0) { $owe | ForEach-Object { Write-Output "  欠金标（还没进门禁）: $_" } }
    if ($probe.Count -gt 0) { $probe | ForEach-Object { Write-Output "  探针/活服务（本就不进门禁）: $_" } }
} else {
    Write-Output "SKIPPED=0（探针/活服务 0，欠金标 0）"
}
$sum = $pass + $fail + $skipped.Count
if ($sum -eq $scope) {
    Write-Output "SCOPE=$scope（PASS $pass + FAIL $fail + SKIPPED $($skipped.Count) = $sum ✓）"
} else {
    Write-Output "SCOPE=$scope（PASS $pass + FAIL $fail + SKIPPED $($skipped.Count) = $sum）!! 三档之和不等于范围：有案既没跑也没被记进 SKIPPED"
}
if ($fail -gt 0) { exit 1 } else { exit 0 }
