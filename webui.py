import streamlit as st
import json
import time
import os
import requests

# 导入后端逻辑和配置
from configs.config import OLLAMA_URL, SD_API_URL
from scripts.llm_director import split_novel
from scripts.t2i_generator import generate_frame
from scripts.i2v_animator import generate_video

# ================= 1. 页面基本配置与自动保存机制 =================
st.set_page_config(layout="wide", page_title="AI 动漫导演工作台", page_icon="🎬")

WORKSPACE_FILE = os.path.join("configs", "workspace.json")


def load_workspace():
    """从本地硬盘读取上次的工作进度"""
    if os.path.exists(WORKSPACE_FILE):
        try:
            with open(WORKSPACE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                st.session_state.novel_input = data.get("novel_input", "")
                st.session_state.custom_prompt = data.get("custom_prompt", "")
                st.session_state.script_json = data.get("script_json", "")
                st.session_state.logs = data.get("logs", "等待执行任务...\n")
                st.session_state.images = data.get("images", [])
                return True
        except Exception:
            pass
    return False


def save_workspace():
    """将当前进度实时保存到本地硬盘"""
    data = {
        "novel_input": st.session_state.get("novel_input", ""),
        "custom_prompt": st.session_state.get("custom_prompt", ""),
        "script_json": st.session_state.get("script_json", ""),
        "logs": st.session_state.get("logs", ""),
        "images": st.session_state.get("images", [])
    }
    os.makedirs("configs", exist_ok=True)
    with open(WORKSPACE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)


# 初始化全局状态
if 'initialized' not in st.session_state:
    if not load_workspace():
        st.session_state.novel_input = ""
        st.session_state.custom_prompt = ""
        st.session_state.script_json = ""
        st.session_state.logs = "等待执行任务...\n"
        st.session_state.images = []
    st.session_state.initialized = True


# ================= 2. 获取本地模型与 LoRA 列表 =================
@st.cache_data(ttl=60)
def get_ollama_models():
    try:
        url = OLLAMA_URL.replace("/api/generate", "/api/tags")
        res = requests.get(url, timeout=2)
        if res.status_code == 200:
            return [m["name"] for m in res.json().get("models", [])]
    except Exception:
        pass
    return ["qwen3.5:4b"]


@st.cache_data(ttl=60)
def get_sd_models():
    try:
        url = SD_API_URL.replace("/sdapi/v1/txt2img", "/sdapi/v1/sd-models")
        res = requests.get(url, timeout=5)
        if res.status_code == 200:
            return [m["title"] for m in res.json()]
    except Exception:
        pass
    return ["animagineXLV31_v31.safetensors"]


@st.cache_data(ttl=60)
def get_sd_loras():
    try:
        url = SD_API_URL.replace("/sdapi/v1/txt2img", "/sdapi/v1/loras")
        res = requests.get(url, timeout=5)
        if res.status_code == 200:
            return ["无 (None)"] + [m["name"] for m in res.json()]
    except Exception:
        pass
    return ["无 (None)"]


# ================= 3. 侧边栏：全局设置区 =================
with st.sidebar:
    st.title("⚙️ 引擎设置")
    st.markdown("---")

    st.subheader("🧠 剧本大模型")
    ollama_models = get_ollama_models()
    selected_llm = st.selectbox("选择大语言模型", ollama_models, index=0 if ollama_models else None)

    st.subheader("🎨 生图大模型")
    sd_models = get_sd_models()
    selected_sd = st.selectbox("选择画图模型", sd_models, index=0 if sd_models else None)

    st.subheader("🔗 角色一致性")
    sd_loras = get_sd_loras()
    selected_lora = st.selectbox("选择人物/画风 LoRA", sd_loras, index=0)
    lora_weight = st.slider("LoRA 权重", min_value=0.1, max_value=1.5, value=0.8, step=0.05)

    st.markdown("---")
    if st.button("🔄 刷新模型列表", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

    st.markdown("<br>", unsafe_allow_html=True)
    if st.button("🗑️ 清空全部工作区 (新建项目)", type="secondary", use_container_width=True):
        st.session_state.novel_input = ""
        st.session_state.custom_prompt = ""
        st.session_state.script_json = ""
        st.session_state.logs = "等待执行任务...\n"
        st.session_state.images = []
        save_workspace()
        st.rerun()

# ================= 4. 主界面布局 =================
st.title("🎬 AI 动漫导演工作台")
col1, col2, col3 = st.columns([3, 2, 5])

# -------- 左侧：输入区 --------
with col1:
    st.subheader("📝 1. 输入素材")
    # 绑定状态，每次输入都会记住
    novel_input = st.text_area("小说原文/文案内容", value=st.session_state.novel_input, height=300)
    custom_prompt = st.text_area("自定义指令 (可选)", value=st.session_state.custom_prompt, height=100)

    # 只要用户打字，就存进 session_state (但在点击按钮时再写硬盘最稳)
    st.session_state.novel_input = novel_input
    st.session_state.custom_prompt = custom_prompt

# -------- 中间：操作区 --------
with col2:
    st.subheader("⚙️ 2. 核心控制台")
    st.markdown("<br>", unsafe_allow_html=True)

    if st.button("① 提取并拆分分镜", use_container_width=True):
        save_workspace()  # 提取前先保存小说原文
        if not novel_input.strip():
            st.error("❌ 请先输入内容！")
        else:
            with st.spinner(f"正在使用 {selected_llm} 拆分剧本..."):
                full_text = f"【特殊要求】{custom_prompt}\n【原文】{novel_input}" if custom_prompt.strip() else novel_input
                scenes = split_novel(full_text, model_name=selected_llm)
                st.session_state.script_json = json.dumps(scenes, ensure_ascii=False, indent=4)
                save_workspace()  # 剧本提取完，立刻保存！
                st.rerun()

    st.markdown("<br><br>", unsafe_allow_html=True)

    if st.button("🎬 ② 一键生成图文与视频", type="primary", use_container_width=True):
        save_workspace()
        if not st.session_state.script_json.strip():
            st.error("❌ 脚本为空！请先提取分镜。")
        else:
            try:
                scenes = json.loads(st.session_state.script_json)
                st.session_state.logs = "🚀 渲染任务已启动...\n"
                save_workspace()
            except Exception as e:
                st.error("❌ JSON 格式错误！")
                scenes = []

            if scenes:
                status_box = st.info("流程启动中...")
                for idx, scene in enumerate(scenes):
                    msg = f"--- 正在处理第 {scene.get('scene_id', idx + 1)} 幕 ---"
                    st.session_state.logs += f"\n{msg}\n"
                    status_box.info(msg)
                    save_workspace()  # 进度保存

                    img_name = f"scene_{scene.get('scene_id', idx + 1)}_{int(time.time())}.jpg"
                    img_path = os.path.join("outputs", "frames", img_name)

                    status_box.warning(f"🎨 SD 正在绘制... (模型: {selected_sd[:15]}...)")
                    actual_lora = None if "无 (None)" in selected_lora else selected_lora

                    success_t2i = generate_frame(
                        prompt=scene.get('t2i_prompt', ''),
                        output_path=img_path,
                        sd_model=selected_sd,
                        lora_name=actual_lora,
                        lora_weight=lora_weight
                    )

                    if success_t2i and os.path.exists(img_path):
                        st.session_state.images.append(img_path)
                        st.session_state.logs += f"✅ 图生成完毕。\n"
                        save_workspace()  # 成功生图后立刻保存！
                    else:
                        st.session_state.logs += f"❌ 生图失败，跳过视频。\n"
                        save_workspace()
                        continue

                    video_prefix = f"Anime_Scene_{scene.get('scene_id', idx + 1)}_{int(time.time())}"
                    status_box.success(f"🎬 正在推流至 ComfyUI 生成视频...")

                    success_i2v = generate_video(img_path, scene.get('i2v_prompt', ''), video_prefix)
                    if success_i2v:
                        st.session_state.logs += f"✅ 视频完成。\n"
                    else:
                        st.session_state.logs += f"❌ 视频失败。\n"

                    save_workspace()  # 视频完成后保存进度！

                status_box.success("🎉 任务全部结束！")
                st.rerun()

# -------- 右侧：输出与结果区 --------
with col3:
    st.subheader("📋 3. 分镜数据 (可编辑)")
    # 让用户可以修改脚本，修改后自动存入 session_state
    modified_script = st.text_area("确认无误后再点击一键生成", value=st.session_state.script_json, height=250)
    if modified_script != st.session_state.script_json:
        st.session_state.script_json = modified_script
        save_workspace()  # 手动修改后自动保存

    st.subheader("🖼️ 实时预览")
    tab_img, tab_log = st.tabs(["生成画廊", "运行日志"])

    with tab_img:
        if st.session_state.images:
            img_cols = st.columns(2)
            for i, img_path in enumerate(st.session_state.images):
                with img_cols[i % 2]:
                    st.image(img_path, caption=f"首帧图 {i + 1}", use_column_width=True)
        else:
            st.info("暂无生成的图片")

    with tab_log:
        st.text_area("实时日志", value=st.session_state.logs, height=200)

if __name__ == "__main__":
    import os, sys, subprocess

    if os.environ.get("RUNNING_STREAMLIT") != "1":
        os.environ["RUNNING_STREAMLIT"] = "1"
        try:
            subprocess.run([sys.executable, "-m", "streamlit", "run", os.path.abspath(__file__)])
        except KeyboardInterrupt:
            pass