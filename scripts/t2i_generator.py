import sys
import os

# 将项目根目录添加到 Python 搜索路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.append(project_root)

import requests
import base64
from configs.config import SD_API_URL, DEFAULT_STYLE_PROMPT, DEFAULT_NEGATIVE_PROMPT


def generate_frame(prompt, output_path, sd_model, lora_name=None, lora_weight=0.8):
    # 1. 动态拼接 LoRA 语法
    lora_trigger = f"<lora:{lora_name}:{lora_weight}>, " if lora_name else ""
    print(f"🎨 正在生首帧图片: {output_path} (模型: {sd_model} | LoRA: {lora_name if lora_name else '无'})")

    # 2. 组合最终的正向提示词
    full_prompt = lora_trigger + DEFAULT_STYLE_PROMPT + prompt

    # 3. 强化画质：追加极其重要的动漫专属反向提示词 (防断肢、防水印、防崩坏)
    final_negative = DEFAULT_NEGATIVE_PROMPT + "nsfw, lowres, (bad), text, error, missing, extra, fewer, cropped, jpeg artifacts, worst quality, bad quality, watermark, displeasing, unfinished, chromatic aberration, scan, scan artifacts"

    # 4. 核心 Payload 也就是发送给 SD 的画图参数
    payload = {
        "prompt": full_prompt,
        "negative_prompt": final_negative,
        "steps": 28,  # 步数提高，增加画面细节
        "width": 1216,  # 【画质飞跃的关键】使用 SDXL 的黄金横屏分辨率！
        "height": 832,  # 画完后丢给 ComfyUI，它会自动帮你裁切成完美的视频尺寸。
        "cfg_scale": 7.0,
        "sampler_name": "Euler a",
        "override_settings": {
            "sd_model_checkpoint": sd_model,
            "CLIP_stop_at_last_layers": 2  # 【二次元画质核心】Clip Skip 设为 2，色彩和线条瞬间变舒服！
        },
        "override_settings_restore_afterwards": False
    }

    try:
        # 将 timeout 增加到 180 秒，防止高分辨率生图时 SD 卡死超时
        response_obj = requests.post(SD_API_URL, json=payload, timeout=180)

        if response_obj.status_code == 200:
            response = response_obj.json()
            if 'images' in response and len(response['images']) > 0:
                image_data = base64.b64decode(response['images'][0])

                # 确保输出文件夹存在
                os.makedirs(os.path.dirname(output_path), exist_ok=True)

                with open(output_path, "wb") as f:
                    f.write(image_data)
                print(f"✅ 图片已成功保存至: {output_path}")
                return True
            else:
                print(f"❌ 生成失败，SD 未返回图片数据: {response}")
                return False
        else:
            print(f"❌ SD API 报错，状态码: {response_obj.status_code}")
            return False

    except requests.exceptions.Timeout:
        print("❌ 连接 SD API 超时！请检查 WebUI 是否在生成其他任务。")
        return False
    except Exception as e:
        print(f"❌ 连接 SD API 失败: {e}")
        return False


# ================= 供直接使用 python 运行的入口 =================
if __name__ == "__main__":
    import subprocess

    # 获取当前脚本的绝对路径
    script_path = os.path.abspath(os.path.join(project_root, "webui.py"))

    print("🚀 检测到直接运行，正在自动启动 Streamlit Web 服务...")
    try:
        subprocess.run([sys.executable, "-m", "streamlit", "run", script_path])
    except KeyboardInterrupt:
        print("\n🛑 已手动停止 Streamlit 服务。")