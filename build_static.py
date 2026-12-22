"""產生可部署到 Vercel 的靜態網站（public/）。

GitHub Actions 每天執行：Tavily 搜尋 → Gemini 出題 → JDK 21 編譯驗證 → 輸出靜態檔。
前端照常讀 /api/status 與 /api/exam，這裡直接把它們寫成靜態 JSON 檔。
只有「即時生成成功且經 JDK 驗證」才輸出；失敗時 exit 1，Vercel 保留前一天的版本。
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import generator

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "public"


def main() -> int:
    generator._load_dotenv()
    progress = generator.Progress()
    generator.build_bank(progress)
    bank = progress.bank
    if not bank or bank.get("mode") != "live":
        print(f"::error::未即時生成成功（{progress.message}），不部署", flush=True)
        return 1
    if not bank.get("verification", {}).get("jdk"):
        print("::error::找不到 JDK 21，題目未經編譯驗證，不部署", flush=True)
        return 1
    if bank.get("note"):  # 例如搜尋失敗、僅靠模型知識出題：仍可部署，但在 log 提醒
        print(f"::warning::{bank['note']}", flush=True)

    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "api").mkdir(parents=True)
    shutil.copy(ROOT / "static" / "index.html", OUT / "index.html")
    shutil.copy(ROOT / "vercel.json", OUT / "vercel.json")
    status = {"stage": "ready", "message": progress.message}
    (OUT / "api" / "status").write_text(json.dumps(status, ensure_ascii=False), encoding="utf-8")
    (OUT / "api" / "exam").write_text(json.dumps(bank, ensure_ascii=False), encoding="utf-8")
    print(f"已輸出 {OUT}：{len(bank['questions'])} 題", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
