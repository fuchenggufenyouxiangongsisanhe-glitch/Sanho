# 空間模擬圖產生工具

產品頁「空間模擬」的圖片由這裡的程式產生，平常更新網站不需要執行。

1. `dl.py`：下載 Polyhaven 的 CC0 家具模型與天空圖。
2. `scene.py <living|bath|terrace|facade> <samples>`：用 Blender（`pip install bpy`）建立場景並算圖，每個場景輸出兩張 EXR。
3. `batch.py all`：把每款產品的拼磚圖貼進場景，輸出到 `media/sim/`，並寫入產品的 `sims` 欄位。

程式內的路徑以 `/tmp/sim`、`/tmp/repo` 為準，換環境時請調整。
