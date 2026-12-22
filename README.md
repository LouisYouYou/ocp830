# 1Z0-830 Java SE 21 擬真測驗

每次啟動系統：
1. 用 Tavily 搜尋 API（免費額度）搜尋**離當天最近**的 1Z0-830 公開資訊，只取高品質社群來源：
   - **CodeRanch** OCPJP 論壇（考生 Passed / Failed 心得串，依討論串編號由新到舊）
   - **selikoff.net**（OCP 21 官方教材作者 Scott & Jeanne 的應考心得）
   - **Medium**（近一年文章）
   - 內容需提到 1Z0-830 或「Java 21＋考試/認證」才採用；三站結果不足 6 筆才補一次不限網站搜尋
   - Reddit 封鎖第三方索引與未授權 API（實測 0 筆 / 403），因此未納入
2. 依搜尋結果生成 **30 題原創擬真題**（英文題目、繁中詳解，比照正式考試的題型）
3. 開啟瀏覽器進入擬真考場：倒數計時、Mark for Review、Review 畫面、自動交卷、依考試目標分析成績

> 不爬取 braindump／外洩真題：違反 Oracle 考生協議與著作權，且答案常有錯。網路資料只用來判斷考點趨勢。

## 啟動
1. 設定 Gemini API key（擇一，到 https://aistudio.google.com/apikey 申請）：
   - 把 `.env.example` 複製成 `.env`，在 `GEMINI_API_KEY=` 後面填入 key
   - 或設定環境變數 `GEMINI_API_KEY`
   - 預設模型 `gemini-3.5-flash-lite`，免費 key 即可出題；可用 `GEMINI_MODEL` 改成其他模型
2. 設定 Tavily 搜尋 key：到 https://app.tavily.com 免費註冊（每月 1,000 次、不需信用卡），在 `.env` 的 `TAVILY_API_KEY=` 後面填入
   - 每次啟動約用 5 次搜尋，一個月約可啟動 200 次
   - 沒填 Tavily key 時，會嘗試 Gemini 內建 Google 搜尋（免費 Gemini key 不支援），失敗則跳過搜尋直接出題，畫面標示「本次未上網搜尋」
3. 雙擊 `start.bat`（第一次會自動建立 venv 並安裝套件）
4. 瀏覽器開啟 http://localhost:8830

## JDK 自動編譯驗證
每題除了題目，Gemini 還要附一支完整的 Java 程式和「預期結果」（輸出內容／編譯失敗／拋出哪個例外）。
系統用本機 JDK 21 實際編譯執行：
1. 結果與標準答案相符 → ✔ 通過
2. 不符 → 連同 JDK 實際輸出送回 Gemini 修正一次，再驗證；仍不符就剔除（會多生成幾題備用）
3. 也會檢查驗證程式確實包含題目上的程式碼（至少 80% 的行）
4. 「Which two statements are true?」這類概念題無法用一支程式驗證，會標示「概念題・未以程式驗證」

安全：模型寫的程式在 Java Security Manager 下執行，只能讀寫暫存資料夾，禁止網路與執行外部程式，逾時 15 秒強制結束。
需要 JDK 21 以上（找不到時跳過驗證並在畫面標示）。

## 備援
- 即時生成失敗 → 用 `data/` 裡最近一次的快取題庫
- 沒有快取 → 用 `seed_questions.json` 內建 15 題（都已用 JDK 21 實際編譯執行驗證過）

## 檔案
| 檔案 | 用途 |
|---|---|
| `generator.py` | Tavily 搜尋（限定 CodeRanch / selikoff.net / Medium，排除外洩題庫網站）→ Gemini 整理考點 → Gemini 生成題目（JSON schema 結構化輸出） |
| `verifier.py` | JDK 編譯驗證（沙箱執行、比對預期結果） |
| `server.py` | 本機 HTTP 伺服器（port 8830），背景生成題庫 |
| `static/index.html` | 考場介面 |
| `data/bank-*.json` | 每次生成的題庫存檔 |

費用參考：每次啟動約 5 次 Tavily 搜尋＋2 次 Gemini 呼叫，都在免費額度內。

## 線上版（Vercel，每日自動更新）

網址：https://ocp830.vercel.app

Vercel 無法執行「數分鐘的出題流程＋JDK 編譯」，因此改由 **GitHub Actions 每天台灣時間 06:00** 執行：
Tavily 搜尋 → Gemini 出題 → JDK 21 驗證 → `build_static.py` 輸出靜態網站 `public/` → 部署到 Vercel。
只有即時生成且經 JDK 驗證成功才部署；失敗時保留前一天的題庫。訪客不會消耗你的 API 額度，key 也不會出現在網站上。

一次性設定（GitHub repo → Settings → Secrets and variables → Actions → New repository secret）：

| Secret | 來源 |
|---|---|
| `GEMINI_API_KEY` | https://aistudio.google.com/apikey |
| `TAVILY_API_KEY` | https://app.tavily.com |
| `VERCEL_TOKEN` | https://vercel.com/account/tokens |

設好後到 Actions 頁 → Daily exam build & deploy → Run workflow 立即跑第一次。專案名稱在 `.github/workflows/daily-exam.yml` 的 `VERCEL_PROJECT`。
