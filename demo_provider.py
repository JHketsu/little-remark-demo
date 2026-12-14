"""Explicit offline example replies; NOT an LLM and NOT production evaluation."""
def respond(system,user,schema):
    if '主题分类器' in system:
        text=user.get('current','')
        intent='intent_10' if any(x in text for x in ['拒绝','同事','帮忙']) else 'intent_2' if 'AI' in text else 'intent_3'
        return {'intent':intent}
    if system.startswith('你是书籍片段使用前检查器'):return {'decision':'unsure'}
    text=user.get('current','')
    if any(x in text for x in ['拒绝','同事','帮忙']):
        reply='你已经很累了，还在顾虑拒绝会不会影响关系。我们先不急着想怎么开口：你最担心对方会怎样回应？';method='区分担忧与已知事实';application='先听见疲惫，再邀请用户说清对他人反应的预测，而不是直接给拒绝话术。'
    elif any(x in text for x in ['工作','简历','无助']):
        reply='投了很多简历却没有回应，这段等待确实会消耗人。没有回应是一件正在发生的事，“我不够好”是你对自己的解释。最近哪一次经历最让你产生这个想法？';method='区分事件与自我评价';application='将求职反馈和整体自我价值分开，邀请用户回到一个具体情境。'
    else:
        reply='这件事让你很自责，好像一次没做好就变成了对整个人的评价。我们可以先停在这一次：当时具体发生了什么？';method='回到具体事件';application='先回应自责，再探索具体事实，不把一次表现等同于整体能力。'
    primary=user.get('primary_psychology',[])
    return {'reply':reply,'applications':[{'method':method,'application':application,'evidence_ids':[primary[0]['evidence_id']]}] if primary else []}
