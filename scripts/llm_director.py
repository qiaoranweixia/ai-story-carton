import sys
import os
import requests
import json
import re
import time

# 解决路径报错
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.append(project_root)

from configs.config import OLLAMA_URL


# ================= 核心大模型调用逻辑 =================
def split_novel(text, model_name="qwen3.5:4b"):
    max_retries = 3
    chat_url = OLLAMA_URL.replace("/generate", "/chat")

    system_prompt = "你是顶级动漫分镜师。你只能回复JSON数组，绝对不能包含任何其他文字、解释或思考过程。"

    payload = {
        "model": model_name,
        # 注意：这里我们去掉了 format: json，防止小模型被憋死
        "messages": [
            {"role": "system", "content": system_prompt},

            # 【核心绝招：伪造记忆】给它一个完美的示范，教它怎么闭嘴
            {"role": "user", "content": "请把这段小说拆成分镜：清晨，艾莉丝在草地上奔跑。"},
            {"role": "assistant",
             "content": '[\n  {\n    "scene_id": 1,\n    "t2i_prompt": "1girl, alice, running, grass, morning, sunlight, masterpiece, best quality",\n    "i2v_prompt": "平移跟拍 (Pan follow)，艾莉丝在清晨的草地上轻快地奔跑，阳光洒在她的头发上。"\n  }\n]'},

            # 然后再提出真正的要求
            {"role": "user", "content": f"【请照猫画虎，处理以下小说，只输出 JSON 数组，绝不要写思考过程！】：\n{text}"}
        ],
        "stream": False,
        "options": {
            "temperature": 0.1,
            "num_ctx": 4096
        }
    }

    for attempt in range(max_retries):
        print(f"\n🧠 正在呼叫 Ollama Chat 接口 (第 {attempt + 1}/{max_retries} 次尝试, 使用模型: {model_name})...")
        try:
            response_obj = requests.post(chat_url, json=payload, timeout=120)

            if response_obj.status_code != 200:
                print(f"❌ Ollama 返回 HTTP 错误: {response_obj.status_code}, 报错内容: {response_obj.text}")
                time.sleep(2)
                continue

            response_data = response_obj.json()
            model_reply = response_data.get("message", {}).get("content", "")

            if not model_reply:
                print(f"⚠️ 警告：大模型未返回有效文本！")
                time.sleep(2)
                continue
            else:
                print(f"🤖 大模型原始输出长度: {len(model_reply)} 字符")

            # 重新启用强大的正则提取，把包裹在废话里的 JSON 抠出来
            match = re.search(r'\[.*\]', model_reply, re.DOTALL)
            if match:
                json_str = match.group(0)
                try:
                    scenes = json.loads(json_str)
                    print(f"✅ 成功从模型提取出 {len(scenes)} 幕分镜！")
                    return scenes
                except json.JSONDecodeError as je:
                    print(f"⚠️ JSON 格式有误: {je}，触发自动重试...")
            else:
                print(f"⚠️ 找不到 [ 和 ] 组成的 JSON 数组，触发自动重试...")
                print(f"模型实际回复的废话是:\n{model_reply}")

        except requests.exceptions.Timeout:
            print("❌ Ollama 响应超时！小说可能太长，或者显存跑满了。")
        except Exception as e:
            print(f"❌ 发生异常: {e}")

        time.sleep(2)

    print("❌ 已达到最大重试次数，小模型今天罢工了，请稍后再试或精简小说字数。")
    return []


# ================= 供单独测试此脚本使用的入口 =================
if __name__ == "__main__":
    test_text = "清晨的阳光透过树叶洒在林间小路上。少女艾莉丝背着书包，轻快地走在上学的路上。突然，草丛里窜出一只发光的蓝色小猫，挡住了她的去路。"
    print("🚀 开始独立测试本地大模型解析...")
    result = split_novel(test_text)

    if result:
        print("\n🎉 最终解析成功！结果如下：")
        print(json.dumps(result, ensure_ascii=False, indent=4))
    else:
        print("\n😭 解析失败，请查看上面的报错信息。")