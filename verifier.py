"""用本機 JDK 實際編譯／執行每題的驗證程式，確認標準答案正確。

每題附帶：
  harness : 完整可執行的 Java 程式（含 main 的類別名為 Main）
  expect  : {"kind": "output" | "compile_error" | "exception" | "none", "value": str}
            output        → value 為預期 stdout（完整）
            compile_error → 預期 javac 編譯失敗
            exception     → value 為預期例外的簡單類別名，如 UnsupportedOperationException
            none          → 概念題，無法以程式驗證

安全：程式由模型產生，執行時開啟 Security Manager（JDK 21 仍支援），
只允許讀寫暫存資料夾，禁止網路、執行外部程式；並有逾時與記憶體上限。
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

TIMEOUT = 15  # 秒


@dataclass
class RunResult:
    compiled: bool
    stdout: str
    stderr: str
    exception: str | None   # 未捕捉例外的簡單類別名
    timed_out: bool = False

    def describe(self) -> str:
        if not self.compiled:
            return "javac 編譯失敗：\n" + self.stderr[:1500]
        if self.timed_out:
            return f"執行逾時（>{TIMEOUT}s）"
        s = f"stdout:\n{self.stdout[:1500]}"
        if self.exception:
            s += f"\n未捕捉例外：{self.exception}\nstderr:\n{self.stderr[:800]}"
        return s


def find_jdk() -> tuple[str, str, str] | None:
    """回傳 (javac, java, 版本字串)；找不到或版本 < 21 回傳 None。
    會解析出真正的 JDK 目錄（Windows 的 Oracle javapath 是啟動器殼，逾時時殺不到真正的 JVM）。"""
    exe = ".exe" if os.name == "nt" else ""
    homes = []
    if os.environ.get("JAVA_HOME"):
        homes.append(Path(os.environ["JAVA_HOME"]))
    java_on_path = shutil.which("java")
    if java_on_path:
        try:
            out = subprocess.run([java_on_path, "-XshowSettings:properties", "-version"],
                                 capture_output=True, text=True, timeout=30).stderr
            m = re.search(r"java\.home = (.+)", out)
            if m:
                homes.append(Path(m.group(1).strip()))
        except (OSError, subprocess.SubprocessError):
            pass
    for home in homes:
        javac, java = home / "bin" / f"javac{exe}", home / "bin" / f"java{exe}"
        if javac.exists() and java.exists():
            out = subprocess.run([str(javac), "-version"], capture_output=True, text=True).stdout.strip()
            m = re.search(r"(\d+)(\.[\d.]+)?", out)
            if m and int(m.group(1)) >= 21:
                return str(javac), str(java), m.group(0)
    return None


def _run(cmd: list[str], cwd: Path, timeout: float) -> tuple[int | None, str, str]:
    """執行並擷取輸出；逾時則連同子行程整棵殺掉。回傳 (exit code 或 None 表示逾時, stdout, stderr)。"""
    p = subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    try:
        out, err = p.communicate(timeout=timeout)
        return p.returncode, out, err
    except subprocess.TimeoutExpired:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
        else:
            p.kill()
        try:
            out, err = p.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            out, err = "", ""
        return None, out or "", err or ""


def _norm(s: str) -> str:
    return "\n".join(line.rstrip() for line in s.replace("\r\n", "\n").strip().split("\n"))


def _policy(work: Path) -> str:
    esc = str(work).replace("\\", "\\\\")
    return f"""grant codeBase "{(work / 'out').as_uri()}/-" {{
  permission java.io.FilePermission "{esc}", "read";
  permission java.io.FilePermission "{esc}\\\\-", "read,write,delete";
  permission java.io.FilePermission "-", "read,write,delete";
  permission java.util.PropertyPermission "*", "read";
  permission java.lang.RuntimePermission "modifyThread";
  permission java.lang.RuntimePermission "modifyThreadGroup";
  permission java.lang.RuntimePermission "accessDeclaredMembers";
  permission java.lang.RuntimePermission "getClassLoader";
  permission java.lang.RuntimePermission "exitVM.*";
  permission java.lang.reflect.ReflectPermission "suppressAccessChecks";
}};
"""


def run_java(jdk: tuple[str, str, str], source: str) -> RunResult:
    javac, java, _ = jdk
    work = Path(tempfile.mkdtemp(prefix="ocp-verify-"))
    try:
        (work / "out").mkdir()
        (work / "Main.java").write_text(source, encoding="utf-8")
        code, out, err = _run([javac, "-encoding", "UTF-8", "-nowarn", "-d", "out", "Main.java"], work, 60)
        if code != 0:
            return RunResult(False, "", out + err, None, timed_out=code is None)
        (work / "sandbox.policy").write_text(_policy(work), encoding="utf-8")
        code, stdout, stderr = _run(
            [java, "-Xmx256m", "-Djava.security.manager",
             f"-Djava.security.policy=={work / 'sandbox.policy'}",
             "-Dfile.encoding=UTF-8", "-Dstdout.encoding=UTF-8", "-Dstderr.encoding=UTF-8",
             "-Duser.language=en", "-Duser.country=US", "-cp", "out", "Main"], work, TIMEOUT)
        if code is None:
            return RunResult(True, stdout, stderr, None, timed_out=True)
        r = subprocess.CompletedProcess([], code, stdout, stderr)
        m = re.search(r'Exception in thread "[^"]*" ([\w.$]+)', r.stderr)
        exc = m.group(1).rsplit(".", 1)[-1] if m else None
        return RunResult(True, r.stdout, r.stderr, exc)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def code_coverage(code: str, harness: str) -> float:
    """題目程式碼中（去掉註解與空白行後）有多少比例的行出現在驗證程式裡。"""
    def lines(t):
        out = []
        for ln in t.replace("\r\n", "\n").split("\n"):
            ln = re.sub(r"//.*$", "", ln).strip()
            if ln and ln not in ("{", "}", "};", "...") and not ln.startswith(("/*", "*")):
                out.append(" ".join(ln.split()))
        return out
    want = lines(code)
    if not want:
        return 1.0
    have = set(lines(harness))
    return sum(ln in have for ln in want) / len(want)


def check(q: dict, res: RunResult) -> str | None:
    """回傳 None 表示通過；否則回傳不符原因。"""
    if q.get("code", "").strip() and code_coverage(q["code"], q["harness"]) < 0.8:
        return "驗證程式沒有包含題目中的程式碼（必須原樣放入題目程式碼）"
    kind, value = q["expect"]["kind"], q["expect"]["value"]
    correct = [q["options"][i] for i in q["answer"]]
    if res.timed_out:
        return "執行逾時"
    if kind == "compile_error":
        if res.compiled:
            return "預期編譯失敗，但實際編譯成功"
        if not any("compil" in o.lower() for o in correct):
            return "實際編譯失敗，但標準答案不是 Compilation fails 類選項"
        return None
    if not res.compiled:
        return "實際編譯失敗，但預期可編譯"
    if kind == "exception":
        if res.exception is None:
            return f"預期拋出 {value}，但實際正常結束"
        if res.exception != value.rsplit(".", 1)[-1]:
            return f"預期拋出 {value}，實際拋出 {res.exception}"
        if not any("exception" in o.lower() or value in o for o in correct):
            return "實際拋出例外，但標準答案不是例外類選項"
        return None
    # output
    if res.exception:
        return f"預期正常輸出，但實際拋出 {res.exception}"
    actual = _norm(res.stdout)
    if actual != _norm(value):
        return f"預期輸出 {value!r}，實際輸出 {actual!r}"
    # 交叉檢查：若某選項文字恰為實際輸出，標準答案必須包含它
    flat = " ".join(actual.split())
    hit = [i for i, o in enumerate(q["options"]) if " ".join(o.split()) == flat]
    if hit and not set(hit) & set(q["answer"]):
        return f"實際輸出對應選項 {chr(65 + hit[0])}，但標準答案為 " + ",".join(chr(65 + a) for a in q["answer"])
    return None


def verify_all(jdk, questions: list[dict], on_progress=None) -> list[tuple[dict, RunResult | None, str | None]]:
    """平行驗證；回傳 [(題目, 執行結果, 失敗原因或 None)]。kind=none 的題目結果為 (q, None, None)。"""
    done = 0

    def one(q):
        nonlocal done
        if q["expect"]["kind"] == "none" or not q.get("harness", "").strip():
            r = (q, None, None)
        else:
            res = run_java(jdk, q["harness"])
            r = (q, res, check(q, res))
        done += 1
        if on_progress:
            on_progress(done, len(questions))
        return r

    with ThreadPoolExecutor(max_workers=4) as ex:
        return list(ex.map(one, questions))
