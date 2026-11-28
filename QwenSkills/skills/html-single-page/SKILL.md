---
name: html-single-page
description: 做单文件 HTML 网页（讲解页、小工具、演示动画），双击就能离线打开时用
keywords: html, 网页, 页面, 演示, 单文件, javascript, css, 动画, canvas
---

## 步骤
1. 一个 index.html 装下全部：`<style>` 在 head 里，`<script>` 放在 body 最后。不引用外部 CSS/JS/字体/图片。
2. 开头固定写：`<!DOCTYPE html>`、`<meta charset="utf-8">`、
   `<meta name="viewport" content="width=device-width, initial-scale=1">`。
3. 先写结构和样式，运行检查；再加脚本，再检查。
4. 每次改完运行 `run_skill_script("html-single-page", "scripts/check_html.py", ["index.html"])`，改到通过。

## 规矩
- 尺寸用 rem / % / flex，手机宽度 375px 也不能横向溢出。
- 动画用 requestAnimationFrame，不要 setInterval 跑 60 帧。
- 按钮、滑条要有文字标签；数字显示带单位。
- JS 里取元素用 id，且这个 id 必须在 HTML 里存在（检查脚本会核对）。

## 常见错误
- 脚本放在 head 里又没等 DOMContentLoaded：getElementById 拿到 null。
- 中文乱码：漏了 `<meta charset="utf-8">`，或者文件没用 UTF-8 存。
