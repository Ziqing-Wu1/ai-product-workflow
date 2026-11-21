---
version: v1
date: 2026-11-21
parent: none
hypothesis: 基线，无假设。本版目的只有一个——在改动之前把现状原样冻结，作为后续所有对比的对照组。
changed_files: 全部（首次抽取）
source: src/run_idea.py 中硬编码的 system_prompt 与 build_tasks() 四个任务模板，原文照抄未改一字
note: 抽取本身不构成一次迭代；v1 的指标结果就是「改之前」的数字
---
