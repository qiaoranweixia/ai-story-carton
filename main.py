import os
from configs.config import *
from scripts.llm_director import split_novel
from scripts.t2i_generator import generate_frame
from scripts.i2v_animator import generate_video

def process_novel(novel_path):
    print(f"========== 🎬 开始处理小说: {novel_path} ==========")

    # 1. 读取小说
    with open(novel_path, 'r', encoding='utf-8') as f:
        novel_text = f.read()

    # 2. AI 导演拆分分镜 (Ollama)
    scenes = split_novel(novel_text)

    for idx, scene in enumerate(scenes):
        print(f"\n---> 正在处理第 {idx+1} 幕: {scene.get('scene_description', '未命名')}")

        # 3. 生成关键帧图片 (T2I)
        img_path = os.path.join("outputs", "frames", f"scene_{idx+1}.jpg")
        generate_frame(scene['t2i_prompt'], img_path)

        # 4. 生成视频片段 (I2V)
        video_prefix = f"anime_scene_{idx+1}"
        generate_video(img_path, scene['i2v_prompt'], video_prefix)

    print("\n========== 🎉 全部分镜处理完成！ ==========")

if __name__ == "__main__":
    # 测试入口
    sample_novel = "inputs/novels/sample.txt"
    if os.path.exists(sample_novel):
        process_novel(sample_novel)
    else:
        print(f"请先在 {sample_novel} 中写入小说内容！")
