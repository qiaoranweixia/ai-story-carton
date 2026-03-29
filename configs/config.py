# 全局网络配置
# 因为所有软件都在同一台电脑上，使用 127.0.0.1 永远不会因为断网或路由器重启而失效！
SERVER_IP = "192.168.0.104"

OLLAMA_URL = f"http://{SERVER_IP}:11434/api/generate"
SD_API_URL = f"http://{SERVER_IP}:7860/sdapi/v1/txt2img"
COMFYUI_URL = f"http://{SERVER_IP}:8187"  # 注意你之前说 ComfyUI 是 8187 端口

# 默认风格提示词 (保证动漫风格统一)
DEFAULT_STYLE_PROMPT = "masterpiece, best quality, highres, anime style, studio ghibli, vivid colors, highly detailed, "
DEFAULT_NEGATIVE_PROMPT = "worst quality, low quality, bad anatomy, bad hands, missing fingers, text, watermark, "

# ================= 默认回退配置 =================
SD_MODEL_NAME = "animagineXLV31_v31.safetensors"