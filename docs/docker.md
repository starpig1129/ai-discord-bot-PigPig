# Docker 部署與從 tmux 切換

## 架構
- `Dockerfile`：python:3.11-slim + ffmpeg、libopus、chromium/chromium-driver。不含 torch（用 `--build-arg INSTALL_TORCH=1` 才安裝，僅 `embedding_provider: huggingface` 需要）。
- `compose.yml`：單一 `bot` 服務，`restart: unless-stopped`（主機重開、當機、自動更新後結束都會自動拉起）。
- Volume：`./data`、`./configs`、`./logs`；秘密只放主機的 `.env`（`chmod 600`），以 `env_file` 傳入。
- 儀表板埠 8000（依 `configs/base.yaml` 的 `dashboard.port`）。

## Qdrant / Ollama / vLLM（已是 docker）
bot 透過外部網路 `pigpig-net`（可用 `LLM_NETWORK` 改名）與它們互通：
```bash
docker network create pigpig-net
docker network connect pigpig-net <qdrant容器> ; docker network connect pigpig-net <ollama容器> ; docker network connect pigpig-net <vllm容器>
```
然後把 `configs/memory.yaml`、`configs/llm.yaml` 中的 `localhost`/`127.0.0.1` 改成容器名稱，例如 `qdrant_url: http://qdrant:6333`、`ollama_url: http://ollama:11434`、`vllm_url: http://vllm:8181`。bot 本身不需要 GPU，GPU 由各自的容器保留。

## Discord 內自動更新（容器模式）
`PIGPIG_DOCKER=1` 時，更新流程不變（下載 release → 備份 → 覆蓋 `/app` 程式碼，`data/`、`configs/`、`logs/` 受保護），差別只在最後：進程直接結束，由 restart policy 重新啟動，新進程就載入更新後的程式碼。
取捨：
- 更新後的程式碼存在容器可寫層，**重啟會保留，但 `docker compose up -d --build`（重建容器）會回到映像內的程式碼**。所以手動 rebuild 前請先 `git pull` 到想要的版本。
- 新版若新增 pip 依賴，自動更新不會安裝，需要 rebuild 映像。
- 回滾：`docker compose up -d --force-recreate` 並用舊 tag 的映像（`PIGPIG_TAG=3.6.0`）。資料庫是 volume，回滾不會還原；更新前先備份 `data/`。

## 切換步驟（tmux → Docker）
1. `git pull`（jules），`cp ".env Example" .env` 或沿用舊 `.env`；把現有 `data/`、設定複製成 `./data`、`./configs`（沒有 configs 時首次啟動會自動從 `base_configs` 複製）。
2. 改 `configs/*.yaml` 內的服務位址（見上），建立 `pigpig-net` 並連接現有容器。
3. `docker compose build`，確認成功。
4. 停掉 tmux 的 bot（同一個 token 不能同時跑兩份），`docker compose up -d`。
5. 看 `docker compose logs -f bot`；測音樂、吃什麼、儀表板、記憶。
6. 有問題：`docker compose down`，重開 tmux，兩邊共用同一份 `data/` 可立即回退。
7. 穩定後 `systemctl enable docker`（確保開機自動啟動），移除 tmux 與舊重啟腳本。

## 注意
- `data/` 擁有者要與容器使用者（root）可互通；用 root 跑最簡單。
- Chrome 需要 `shm_size`；程式已使用 `--no-sandbox`。
- 修改 Dockerfile 後 CI 沒有 build 檢查；請在主機上實際 `docker compose build` 驗證。
