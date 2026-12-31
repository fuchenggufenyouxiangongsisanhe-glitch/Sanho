# 三和磁磚 SANHO 官方網站

靜態網站。內容與圖片都放在這個倉庫裡，透過 `/admin/` 後台以表單編輯；每次存檔後由雲端自動重新產生網站。

| 資料夾 | 內容 |
| --- | --- |
| `content/` | 網站內容（產品、系列、作品實照、電子目錄、消息、知識、經銷據點、網站設定），JSON 格式，由後台編輯 |
| `media/` | 原始圖片，由後台上傳 |
| `admin/` | 管理後台（Sveltia CMS）與設定檔 `config.yml` |
| `build/` | 網站產生器（Python）、版型 `templates/`、樣式與程式 `static/` |
| `functions/` | 舊網址（`*.php`）轉到新頁面的轉址程式 |
| `dist/` | 產生出來的網站（不進倉庫） |

## 在自己電腦產生網站

```
pip install -r requirements.txt
python build/gen.py        # 輸出到 dist/
python -m http.server -d dist 8000
```

## 部署（Cloudflare Pages）

- Build command：`pip install -r requirements.txt && python build/gen.py`
- Build output directory：`dist`
- 環境變數：`PYTHON_VERSION=3.13`

## 後台登入

`admin/config.yml` 的 `backend.repo` 要填這個倉庫的「帳號/名稱」。以 GitHub 帳號登入，
需要另外架一個免費的登入服務（Sveltia CMS Authenticator），並把它的網址填到 `backend.base_url`。
