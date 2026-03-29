import sys
import os
import json
import requests
import time
import random

# 将项目根目录添加到 Python 搜索路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.append(project_root)

from configs.config import COMFYUI_URL


def upload_image_to_comfyui(image_path):
    """将生成的首帧图上传到 ComfyUI 服务器"""
    print(f"📤 正在上传参考图到 ComfyUI...")
    try:
        if not os.path.exists(image_path):
            print(f"❌ 找不到图片文件: {image_path}")
            return None

        with open(image_path, "rb") as f:
            files = {"image": f}
            res = requests.post(f"{COMFYUI_URL}/upload/image", files=files, timeout=30)
            if res.status_code == 200:
                return res.json()["name"]
            else:
                print(f"❌ 上传失败: {res.text}")
                return None
    except Exception as e:
        print(f"❌ 连接 ComfyUI 上传失败: {e}")
        return None


def wait_for_completion(prompt_id):
    """轮询等待 ComfyUI Wan2.2 渲染完成"""
    print("⏳ 视频任务已加入 ComfyUI 队列，Wan2.2 渲染较慢，请耐心等待...")
    error_count = 0
    while True:
        try:
            # 查询历史记录看是否完成
            history_res = requests.get(f"{COMFYUI_URL}/history/{prompt_id}", timeout=10)
            if history_res.status_code == 200:
                history_data = history_res.json()
                if prompt_id in history_data:
                    task_info = history_data[prompt_id]

                    # 检查是否真的有产出物 (outputs)
                    if 'outputs' in task_info and task_info['outputs']:
                        print("🎉 视频渲染真正完成，且有文件输出！")
                        return True
                    else:
                        print("⚠️ 警告：ComfyUI 任务结束了，但没有输出任何视频文件！")
                        print("👉 可能原因：1. 走了缓存；2. workflow_api.json 里没有连接 '保存视频' 节点；3. 后台报错了。")
                        return False

            # 可选：查询队列状态，防止一直在傻等一个不存在的任务
            queue_res = requests.get(f"{COMFYUI_URL}/queue", timeout=10)
            if queue_res.status_code == 200:
                queue_data = queue_res.json()
                pending = [p[1] for p in queue_data.get("queue_pending", [])]
                running = [p[1] for p in queue_data.get("queue_running", [])]
                if prompt_id not in pending and prompt_id not in running and prompt_id not in history_data:
                    print("❌ 任务在 ComfyUI 中意外消失或出错被中断！请检查 ComfyUI 控制台报错。")
                    return False

            error_count = 0  # 重置错误计数
        except requests.exceptions.RequestException:
            error_count += 1
            if error_count > 5:
                print("❌ 连续 5 次无法连接 ComfyUI，放弃等待。请检查 ComfyUI 是否崩溃。")
                return False

        time.sleep(5)  # 每 5 秒查一次进度


def generate_video(image_path, action_prompt, output_prefix):
    """供主程序调用的核心视频生成函数"""
    print(f"\n🎬 开始构建视频任务: {output_prefix}")

    comfy_image_name = upload_image_to_comfyui(image_path)
    if not comfy_image_name:
        return False

    workflow_path = os.path.join(project_root, "configs", "workflow_api.json")
    try:
        with open(workflow_path, "r", encoding="utf-8") as f:
            workflow = json.load(f)
    except Exception as e:
        print(f"❌ 读取工作流文件失败: {e}。请确保 configs/workflow_api.json 存在！")
        return False

    try:
        # 1. 篡改 ComfyUI 基础节点参数
        workflow["97"]["inputs"]["image"] = comfy_image_name
        workflow["218"]["inputs"]["text"] = action_prompt
        workflow["204"]["inputs"]["filename_prefix"] = output_prefix
        workflow["189"]["inputs"]["noise_seed"] = random.randint(10000000000, 99999999999)

        # ================== 恢复你写的强力补丁 ==================
        # 2. 强制替换为本地真实存在的 GGUF 模型
        if "237" in workflow and "unet_name" in workflow["237"]["inputs"]:
            workflow["237"]["inputs"]["unet_name"] = "wan22RemixT2VI2V_i2vHighV30-Q4_K_M.gguf"
        if "238" in workflow and "unet_name" in workflow["238"]["inputs"]:
            workflow["238"]["inputs"]["unet_name"] = "wan22RemixT2VI2V_i2vLowV30-Q4_K_M.gguf"
        # =========================================================

        # 3. 全局自动修复 Lanczos GPU 报错 (强力防御机制)
        for node_id, node_info in workflow.items():
            if "inputs" in node_info:
                # 遍历这个节点所有的输入参数
                for key, val in node_info["inputs"].items():
                    # 只要值是字符串，且内容是 lanczos (不区分大小写)，就强制替换！
                    if isinstance(val, str) and val.lower() == "lanczos":
                        workflow[node_id]["inputs"][key] = "bicubic"
                        print(f"🔧 成功拦截异常！已将节点 {node_id} 的 [{key}] 参数从 Lanczos 修复为 bicubic！")

    except KeyError as e:
        print(f"❌ JSON 节点替换失败，找不到对应的节点 ID: {e}。请检查你的 workflow_api.json！")
        return False
    except KeyError as e:
        print(f"❌ JSON 节点替换失败，找不到对应的节点 ID: {e}。请检查你的 workflow_api.json！")
        return False

    payload = {"prompt": workflow}
    try:
        res = requests.post(f"{COMFYUI_URL}/prompt", json=payload, timeout=30)
        if res.status_code == 200:
            prompt_id = res.json().get("prompt_id")
            print(f"✅ 任务已成功提交至 ComfyUI！(Prompt ID: {prompt_id})")
            return wait_for_completion(prompt_id)
        else:
            print(f"❌ 任务提交失败: {res.text}")
            return False
    except Exception as e:
        print(f"❌ 连接 ComfyUI 提交任务失败: {e}")
        return False


# ================= 供单独测试使用 =================
if __name__ == "__main__":
    # 找一张存在的图片来测试
    test_img = os.path.join(project_root, "outputs", "frames", "test_frame.jpg")
    print("🚀 开始独立测试 ComfyUI 视频渲染...")
    if not os.path.exists(test_img):
        print(f"请先在对应目录放一张测试图片：{test_img}")
    else:
        success = generate_video(test_img, "Slow zoom in, the girl is walking forward smoothly", "Test_Anime_Video")
        if success:
            print("🎉 测试完毕，请去 ComfyUI 的 output 文件夹查看生成的视频。")