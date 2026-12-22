---
# Leave the homepage title empty to use the site title
title:
date: 2026-12-22
type: landing

sections:
  - block: hero
    content:
      title: |
        <div style="font-size: 32px; font-weight: bold;">数据工程与多模态智能实验室</div><div style="font-size: 18px; font-weight: bold; line-height: 2.5;">Data Engineering & Multimodal Intelligence Laboratory (DEMI)</div>
      image:
        filename: 人大照片.png
      text: |
        中国人民大学数据工程与多模态智能实验室（DEMI Lab）由李直旭教授担任主任，聚焦数据工程与多模态智能，围绕知识记忆、多模因果、可信检索和多模智能四个小组开展协同研究。实验室长期关注大语言模型、知识工程、多模态推理、安全可信人工智能与智能决策，持续推进科研成果、人才培养与产业合作的融合创新。

  - block: collection
    id: research-groups
    content:
      title: 科研小组
      subtitle: Research Groups
      filters:
        folders:
          - post
      sort_by: Params.priority
      sort_ascending: true
    design:
      columns: '2'
      view: showcase
      flip_alt_rows: true

  - block: markdown
    content:
      title: 本科生先锋队
      subtitle: Undergraduate Pioneers
      text: |
        当前在管理名单内、且为中国人民大学在读本科生的成员将在这里展示。暂未提供照片的成员使用统一卡通头像。

        {{< pioneers >}}

---
