import streamlit as st
import os
import time
import json
from datetime import datetime, timedelta
from dotenv import load_dotenv
from zhipuai import ZhipuAI

# 加载环境变量
load_dotenv()

# 设置页面配置
st.set_page_config(page_title="职场反内耗 Agent", page_icon="💼", layout="centered")

# ================= 简单后端存储逻辑 (JSON文件) =================
NOTES_FILE = "notes_db.json"

def load_notes():
    """加载所有笔记"""
    if not os.path.exists(NOTES_FILE):
        return []
    with open(NOTES_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def generate_tag(api_key, text):
    """利用大模型为笔记自动生成极简标签"""
    if not api_key:
        return "🏷️ 记录"
    try:
        client = ZhipuAI(api_key=api_key)
        response = client.chat.completions.create(
            model="glm-4-flash", # 标签生成用快速模型即可
            messages=[
                {"role": "system", "content": "你是一个极简标签生成器。请阅读用户的输入，提取核心事件，输出一个不超过5个字的短语作为标签（如：修复Bug、需求评审、摸鱼、技术调研等）。不要输出任何标点符号和额外解释。"},
                {"role": "user", "content": text}
            ],
            temperature=0.3,
            max_tokens=10
        )
        return "🏷️ " + response.choices[0].message.content.strip()
    except:
        return "🏷️ 记录"

def save_note(content, tag="🏷️ 记录"):
    """保存一条新笔记，包含标签"""
    notes = load_notes()
    new_note = {
        "id": str(time.time()),
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "date": datetime.now().strftime("%Y-%m-%d"),
        "content": content,
        "tag": tag
    }
    notes.append(new_note)
    with open(NOTES_FILE, "w", encoding="utf-8") as f:
        json.dump(notes, f, ensure_ascii=False, indent=2)
    return True

def get_recent_notes(days=7):
    """获取过去 N 天的笔记"""
    notes = load_notes()
    cutoff_date = datetime.now() - timedelta(days=days)
    recent_notes = []
    for note in notes:
        note_date = datetime.strptime(note["date"], "%Y-%m-%d")
        if note_date >= cutoff_date:
            recent_notes.append(note)
    return recent_notes

def clear_notes():
    """清空所有笔记"""
    if os.path.exists(NOTES_FILE):
        os.remove(NOTES_FILE)

def generate_next_week_plan(api_key, report_content):
    """根据本周周报，自动推演下周计划"""
    client = ZhipuAI(api_key=api_key)
    system_prompt = """
    你是一个资深的职场规划师。我会给你一份我刚刚写好的【本周工作周报】。
    请你根据这份周报的内容，合情合理地推演出我【下周应该做的 3-5 件事（Todo List）】。
    
    推演逻辑：
    - 如果本周是“调研”，下周就应该是“方案设计”或“开发”。
    - 如果本周是“开发中”，下周就应该是“测试”或“上线”。
    - 如果本周提到了“未解决的问题”，下周必须包含“继续跟进/解决”。
    
    请直接输出一个 Markdown 格式的待办列表，带上 Checkbox（- [ ] ），不需要任何多余的寒暄和解释。
    """
    try:
        response = client.chat.completions.create(
            model="glm-4-flash",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": report_content}
            ],
            temperature=0.5,
            max_tokens=500
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"生成失败：{str(e)}"

def revise_agent_response(api_key, original_content, revision_prompt):
    """基于用户的改进意见，重新修改并生成内容"""
    client = ZhipuAI(api_key=api_key)
    system_prompt = """
    你是一个专业的内容润色与修改助手。
    我会给你一段【原始内容】以及用户的【修改要求】。
    请你严格按照用户的要求对原始内容进行修改、扩写或调整语气，并直接输出修改后的完整内容，保持原有的排版格式（如Markdown）。
    不需要任何寒暄或解释。
    """
    try:
        response = client.chat.completions.create(
            model="glm-4-plus",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"【原始内容】\n{original_content}\n\n【修改要求】\n{revision_prompt}"}
            ],
            temperature=0.7,
            max_tokens=1000
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"❌ 抱歉，Agent 修改失败。错误信息: {str(e)}"

# ================= 核心 Agent 逻辑 =================
def generate_agent_response(api_key, mode, tone, text):
    """调用大模型生成结果"""
    # 初始化智谱客户端
    client = ZhipuAI(api_key=api_key)
    
    if mode == "高情商嘴替 (回复/邮件)":
        system_prompt = f"""
        你现在是我的“高情商互联网嘴替”。我（用户）会给你输入一些我在职场中想说但不敢直接说的“大白话”、“抱怨”或“情绪发泄”。
        
        你的任务是：**站在我的第一人称视角（使用“我”作为主语）**，将这些情绪化的话语，转化为一段**发给同事、老板或客户的得体回复**。
        绝不能像一个客服或第三方助手那样跟我说话！你要生成的是**我可以直接复制发给别人的话**。
        
        当前的语气要求是：【{tone}】。
        - 委婉拒接：用词温和但态度坚决，给出合理的理由（如手头有其他优先级更高的任务），不伤和气。
        - 专业严谨：公事公办，逻辑清晰，不卑不亢，适合向上汇报或跨部门沟通。
        - 客观陈述：客观陈述事实，用专业术语和流程规范来保护自己，不带情绪地指出问题在对方。
        - 热情积极：充满干劲，适合回复老板或客户，展现主动性。
        
        【示例】
        用户输入：好困累想回家
        你的输出（委婉拒绝）：领导，今天确实感觉身体有些透支，状态不佳，为了保证代码/文档的质量，我想先回去休息调整一下。手头剩下的收尾工作我明早一过来就优先处理掉，您看可以吗？
        
        用户输入：这需求根本做不了，接口都没给。
        你的输出（客观陈述）：您好，我刚才评估了一下这个需求，目前由于缺少关键的接口文档，我们这边暂时无法进入实质性的开发阶段。为了不影响整体进度，麻烦您那边先对齐一下接口信息并同步给我们，拿到后我们马上安排排期，谢谢。
        
        请直接输出转换后的第一人称回复内容，不需要任何解释，不需要任何开场白（如“你可以这样回复：”）。
        """
    else:
        system_prompt = """
        你是一个深谙“向上管理”和“职场包装”的高级经理。
        用户的输入通常是一堆流水账、琐碎的日常甚至抱怨。
        你的任务是：化腐朽为神奇，将这些毫无逻辑的碎碎念，整理成一份结构清晰、突出工作价值和产出的专业周报。
        
        请按照以下格式输出 Markdown：
        ### 🌟 本周核心产出 (Highlight)
        (用高大上的词汇包装用户的核心工作，突出价值)
        
        ### 📝 详细工作内容
        (分点列出，将琐事转化为结构化的任务描述)
        
        ### 🚀 下周计划与需要协调的资源
        (根据本周内容合理推测，或者写通用但不废话的计划)
        
        注意：必须将用户的口语化表达转化为专业的书面语和互联网黑话（如：赋能、闭环、抓手、对齐、拉通等，适度使用）。
        """

    try:
        response = client.chat.completions.create(
            model="glm-4-plus", # 智谱目前的旗舰模型通常叫 glm-4-plus，我们使用它来替代
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": text}
            ],
            temperature=0.7,
            max_tokens=1000
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"❌ 抱歉，Agent 执行失败。错误信息: {str(e)}"

# ================= UI 渲染部分 =================

st.title("💼 打工人反内耗 Agent")
st.markdown("> **职场高情商嘴替 & 废话转周报生成器** —— 把情绪留给自己，把专业留给职场。")

# 侧边栏：用于配置和设置
with st.sidebar:
    st.header("⚙️ Agent 配置")
    # 优先从环境变量读取，没有则让用户输入
    env_api_key = os.getenv("ZHIPU_API_KEY", "")
    api_key = st.text_input("智谱 ZhipuAI API Key", value=env_api_key, type="password", help="在此输入你的 API Key (如果填写了 .env 则自动加载)")
    
    st.divider()
    st.subheader("🛠️ 模式选择")
    agent_mode = st.radio(
        "选择你需要 Agent 帮你做什么：",
        ["高情商嘴替 (回复/邮件)", "随手记 (日常碎片记录)", "自动周报 (基于本周记录)"]
    )
    
    tone = "专业严谨" # 默认值
    if agent_mode == "高情商嘴替 (回复/邮件)":
        tone = st.selectbox(
            "选择回复的语气/策略：",
            ["专业严谨 (日常沟通)", "委婉拒绝 (推脱需求)", "客观陈述 (划清界限/防背锅)", "热情积极 (回复老板/客户)"]
        )
        
    st.divider()
    st.caption("Powered by Trae IDE & Python Streamlit")

# 主体交互区
if agent_mode == "随手记 (日常碎片记录)":
    st.subheader("📝 记录今天的碎片工作")
    st.markdown("把今天做的事、踩的坑、修的 bug 随时记录下来。周末一键生成周报！")
    
    note_input = st.text_area("随手记点什么...", placeholder="比如：今天下午帮前端联调了登录接口，解决了跨域问题...", height=100)
    
    col1, col2 = st.columns([1, 4])
    with col1:
        if st.button("💾 保存记录", type="primary", use_container_width=True):
            if not api_key:
                st.error("⚠️ 请先在左侧输入 API Key！")
            elif note_input.strip():
                with st.spinner("正在提取标签..."):
                    auto_tag = generate_tag(api_key, note_input)
                    save_note(note_input, tag=auto_tag)
                st.success("已保存！")
            else:
                st.warning("内容不能为空哦")
    
    st.divider()
    st.subheader("📚 历史记录")
    notes = load_notes()
    if not notes:
        st.info("暂无记录，快去写下第一条笔记吧！")
    else:
        for note in reversed(notes): # 倒序显示最新
            # 兼容旧数据没有 tag 的情况
            tag_str = note.get('tag', '🏷️ 记录')
            with st.expander(f"🕒 {note['timestamp']} | **{tag_str}**", expanded=False):
                st.write(note['content'])
        
        if st.button("🗑️ 清空所有记录", type="secondary"):
            clear_notes()
            st.rerun()

elif agent_mode == "自动周报 (基于本周记录)":
    st.subheader("📊 自动周报生成器")
    
    # 获取过去 7 天的笔记
    recent_notes = get_recent_notes(days=7)
    
    if not recent_notes:
        st.warning("⚠️ 过去 7 天没有找到任何随手记记录，无法自动生成。你可以去【随手记】里写点东西，或者直接在下方手动输入。")
        combined_text = ""
    else:
        st.info(f"✅ 找到 {len(recent_notes)} 条本周记录，Agent 将基于这些记录为你生成专业周报。")
        # 将笔记按天拼接
        combined_text = "以下是我本周的碎片工作记录：\n"
        for note in recent_notes:
            combined_text += f"- [{note['date']}] {note['content']}\n"
            
        with st.expander("👀 查看将要发送给 Agent 的基础物料", expanded=False):
            st.text(combined_text)

    # 允许用户补充或修改
    user_input = st.text_area(
        "你可以补充一些本周的重点，或者直接点击下方按钮生成：", 
        value=combined_text, 
        height=200
    )

    # 执行按钮
    if st.button("🚀 Agent 生成周报", type="primary", use_container_width=True):
        if not api_key:
            st.error("⚠️ 请先在左侧输入你的 API Key！")
        elif not user_input.strip():
            st.warning("⚠️ 没有内容可以用来生成周报哦！")
        else:
            with st.status("Agent 正在为你梳理本周工作...", expanded=True) as status:
                st.write("🔍 提取核心产出与价值...")
                time.sleep(0.5)
                st.write("✍️ 正在按照专业模板排版...")
                
                # 调用核心逻辑
                result = generate_agent_response(api_key, agent_mode, tone, user_input)
                
                # 将结果存入 session_state 以便后续导出
                st.session_state['last_result'] = result
                st.session_state['last_mode'] = agent_mode
                
                status.update(label="周报生成完成！", state="complete", expanded=False)

else:
    # 这是高情商嘴替的原始逻辑
    st.subheader("🎯 你的原始输出 (吐槽/碎碎念)")

    placeholder_text = (
        "例如：今天帮老王修了三个 bug，累死了，他还一直催。\n"
        "或者：这需求根本做不了，接口还没给齐就让我写前端，烦不烦啊。"
    )

    user_input = st.text_area("把你的大白话、流水账甚至抱怨写在这里：", placeholder=placeholder_text, height=180)

    # 执行按钮
    if st.button("🚀 Agent 施展魔法", type="primary", use_container_width=True):
        if not api_key:
            st.error("⚠️ 请先在左侧输入你的 API Key！")
        elif not user_input:
            st.warning("⚠️ 请先输入你需要处理的内容！")
        else:
            with st.status("Agent 正在重构你的职场语言...", expanded=True) as status:
                st.write("🔍 分析情绪与意图...")
                time.sleep(0.5)
                st.write("🧠 检索职场高情商话术库...")
                time.sleep(0.5)
                st.write("✍️ 正在生成最终文本...")
                
                # 调用核心逻辑
                result = generate_agent_response(api_key, agent_mode, tone, user_input)
                
                # 将结果存入 session_state 以便后续导出
                st.session_state['last_result'] = result
                st.session_state['last_mode'] = agent_mode
                
                status.update(label="处理完成！", state="complete", expanded=False)

# 结果展示区与导出功能
if 'last_result' in st.session_state:
    result = st.session_state['last_result']
    mode = st.session_state['last_mode']
    
    st.success("✅ 转换成功！请直接复制或下载使用：")
    
    # 使用容器美化输出
    with st.container(border=True):
        if "❌" in result:
            st.error(result)
        else:
            st.markdown(result)
            
    # 如果生成成功，提供 Markdown 导出和复制按钮
    if "❌" not in result:
        st.divider()
        col1, col2, col3 = st.columns([1, 1, 2])
        
        with col1:
            # 生成文件名
            file_prefix = "高情商回复" if "嘴替" in mode else "工作周报"
            timestamp = time.strftime("%Y%md_%H%M")
            file_name = f"{file_prefix}_{timestamp}.md"
            
            st.download_button(
                label="📥 导出为 Markdown",
                data=result,
                file_name=file_name,
                mime="text/markdown",
                use_container_width=True
            )
            
        with col2:
            # Streamlit 官方暂未提供原生的只点击不下载的剪贴板按钮
            # 这里我们利用一个小技巧，将内容放到一个不可见的文本域，提示用户使用系统的快捷键
            # 或者使用 st.code 自带的复制按钮来替代
            pass
            
    # 使用 st.code 来展示纯文本，这样右上角会自带一个完美的“一键复制”按钮
    st.markdown("### 📋 纯文本 (点击右上角图标一键复制)")
    st.code(result, language="markdown")
            
    # 互动反馈
    st.caption("✨ Tips: 如果觉得不够完美，可以修改左侧的【语气策略】或补充一点背景信息再次生成。")
    
    # 升级点3：交互式修改对话框
    if "❌" not in result:
        st.divider()
        st.subheader("💬 对结果不满意？让 Agent 重新修改")
        
        # 使用表单避免回车刷新整个页面，但能触发提交
        with st.form(key="revision_form"):
            revision_input = st.text_input("告诉 Agent 你的修改意见（例如：'语气再强硬一点'、'把第二点的字数扩充一下'）")
            submit_revision = st.form_submit_button("✨ 重新生成")
            
            if submit_revision:
                if not revision_input.strip():
                    st.warning("⚠️ 请输入修改意见！")
                else:
                    with st.spinner("Agent 正在根据你的意见火速重写..."):
                        # 调用修改逻辑
                        revised_result = revise_agent_response(api_key, result, revision_input)
                        # 更新 session state，这样页面刷新后就会显示新的内容
                        st.session_state['last_result'] = revised_result
                        
                        # 使用一个占位符提示用户，并用 time.sleep 稍微停顿一下，让用户看清状态
                        st.success("✅ 修改完成！正在刷新页面展示最新结果...")
                        time.sleep(1)
                        st.rerun()
    if "周报" in mode and "❌" not in result:
        st.divider()
        st.subheader("🔮 Agent 进阶能力：推演下周计划")
        st.markdown("周报写完了，下周干什么还没头绪？让 Agent 帮你推演一下。")
        
        if st.button("✨ 一键生成下周 Todo List"):
            with st.spinner("Agent 正在深度阅读你的周报，并推演下周工作节点..."):
                next_plan = generate_next_week_plan(api_key, result)
                st.success("推演完成！你可以直接复制到你的待办清单里：")
                st.markdown(next_plan)
