# 审稿与局改

每个需求只允许初稿和一个修改候选。review 对当前整张校样预留一次观察。context.json 使用 task 概括用途，第二次可填 focus 说明修订目标。用 read_image 看返回的 preview，question 原样传入。receipt.json 只带 attempt、proof 与工具真实返回的 observation 字符串。执行 observe 后获得实测数据。每张图最多一次观察，只有候选稿可申请第二次。不另做局部放大请求。

先用原文核对读者真正依赖的条件与归属，再检查画面。不要把能辨认大标题当作读清所有限制的证明。区分容器与实际字行。字行框相交不等于墨迹被遮挡。读图误字不应写回文案。设计意图明确的特写、非对称布局与留白可以直接保留。核对说明与尺寸时区分校样像素和设计像素。

## 保留

没有明确问题、证据互相冲突、只有风格偏好、缺少工具或局改无法解决时，用 keep 关闭任务并保留合格原稿。没有可信证据不得声称已经看图或已完成修复。

## 唯一修改

change.json 带 reason 和非空 changes。每项只含 id 和 style，ID 必须是现有文字或分组，每个 ID 只出现一次。只改目标属性，不能更换图库图、二维码、HTML 结构、事实或文案。允许的属性见 scripts/changes.py 中的 OPTIONS。颜色、字号、行高、间距、现有定位、字距、圆角和文字换行等值均使用 CSS 字符串，不写 !important。

```json
{"reason":"浅底上的联系说明不易辨认，保留原位置和分组","changes":[{"id":"where","style":{"color":"#163634"}}]}
```

```sh
python -B scripts/poster.py revise --work "$WORK" --input change.json
```

若初稿已经被硬检拒绝，phase 为 repair，只能用 revise 提交一次修复后的 css，可附 body。此时尚无合格原稿，修好后只验收，不再修改。失败时没有交付物。

phase 为 verify 时以 review 和 observe 查看候选校样。比较目标是否真有改善及原稿优点有无损失。只在确有改善且无新问题时执行 adopt，否则 rollback。遇到 fallback 已经回退，不得再次提交。最终用 status 查 closed 与 selected。预览、候选和失败记录不作正式交付。

## 复核信息层次

判断新稿时，再读一遍先前能快速区分的日期、类别、岗位、例外和条件。色彩有时也在传递分组关系。局部对比更强但另一条线索变弱时，权衡读者实际获得和失去的信息。有疑问可回到首稿。
