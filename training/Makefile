# AI Agent 实战 · 第二版 培训材料构建入口
# 章序与来源唯一映射见 course.json；所有产物落在 build/ 与 dist/（均 gitignore）。

.PHONY: help sample slides chapter labs agenda instructor check all clean

PYTHON ?= python3
BUILD  := $(PYTHON) scripts/build.py
CHECK  := $(PYTHON) scripts/check.py

help:
	@echo "make -C training <target>"
	@echo "  sample              第1、3章课件 + 实验0/1 + 议程 + 讲师版"
	@echo "  slides              全部已编写章节的合订与逐章课件"
	@echo "  chapter CHAPTER=N   单章课件"
	@echo "  labs                全部已编写实验手册"
	@echo "  agenda              培训议程"
	@echo "  instructor          讲师备注版"
	@echo "  check               引用/PDF/原书基线检查"
	@echo "  all                 构建全部已编写材料"
	@echo "  clean               清理 build/ 与 dist/"

sample:
	$(BUILD) sample

slides:
	$(BUILD) slides

chapter:
	$(BUILD) chapter --chapter $(CHAPTER)

labs:
	$(BUILD) labs

agenda:
	$(BUILD) agenda

instructor:
	$(BUILD) instructor

check:
	$(CHECK) all

all:
	$(BUILD) all

clean:
	rm -rf build/* dist/*
