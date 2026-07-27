# 三衍进化引擎

[English](README.md) | [简体中文](README.zh-CN.md)

[![CI](https://github.com/Offwhite-Del/threeyan-evolution-engine/actions/workflows/ci.yml/badge.svg)](https://github.com/Offwhite-Del/threeyan-evolution-engine/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![MIT License](https://img.shields.io/badge/License-MIT-D6A24A.svg)](LICENSE)

![密封证据经过人工审阅门，分成六条受控的合成测试路径](docs/assets/repository-cover.jpg)

> **V50 Candidate / Canary（候选 / 金丝雀）**——仅供本地、需人工审阅、尚未部署。

**密封证据，生成有边界的候选材料，并把最终决定留给人。**

| 状态 | 范围 |
|---|---|
| **已实现** | `industrial_v50`：确定性、需人工审阅的候选生成 |
| **仅提案** | 通用 Evidence-to-Eval 编译器、CLI 与适配器 |
| **实验尚未运行** | 产品增益 A/B、外部采用、生成资产接入真实 CI |

这里的 **Canary（金丝雀）** 指故意缩小范围、降低风险的先行实现：先用它暴露问题，再决定是否扩大使用。它表达的是“先验证这条边界”，不是“已经生产就绪”。

三衍进化引擎 V50 是一个确定性的安全内核：它把一份已经密封且有证据支持的工业案例，转换成有边界、只供审阅的测试候选，包括假设、只观察不操作的验证计划、红队检查、缺失证据清单，以及最多六个只改变单一变量的合成测试样本。

它不是自动控制系统、现场诊断权威，也不会把生成内容自动写入知识库。所有生成物都明确标记为候选材料，必须由人审阅。

## 仓库包含什么

| 目录 | 作用 |
|---|---|
| `industrial_v50/` | 严格数据模型、硬门、确定性生成器、运行器、审阅流程与命令行 |
| `examples/industrial_v50/` | 完全合成且已密封的演示输入，不含客户或现场数据 |
| `tests/industrial_v50/` | 安全、存储、答案泄漏、审阅、确定性和公开边界测试 |
| `scripts/validate_public_package.py` | 发现私有标记、危险路径、意外文件或错误示例时失败关闭 |

运行时代码只使用 Python 标准库。开发和验证需要 **Python 3.10 或更高版本**。
公开候选不包含 Provider 适配器、API 客户端、网络调用或自动知识晋级路径。

## 研究方向

旧项目确实运行了很多代，但代数和内部适应度没有证明开发者价值。当前提出的通用方向是 **Evidence-to-Eval（证据到评测）**：把一次真实、可复现的 AI/Agent 失败，转换成可供现有 CI 或评测系统执行的盲测回归资产，并保留证据来源与人工审阅。

这个方向尚未由当前 V50 包实现，也不会恢复已经退役的自治循环。它是一项可证伪的研究提案，不是承诺路线图。进一步判断前请先阅读证据和停止线：

- [项目血缘](docs/HISTORY.md)
- [旧资产审计](docs/LEGACY-AUDIT.md)
- [产品方向与竞品边界](docs/PRODUCT.md)
- [通用 v0.2 架构提案](docs/ARCHITECTURE-v0.2.md)
- [外部 OSS canary 预检](docs/CANARY-REPORT.md)

## 安装

可以直接在仓库中运行，也可以安装本地副本：

```bash
python -m pip install -e .
threeyan-v50 --help
```

运行时没有第三方依赖；可编辑安装只用于提供 `threeyan-v50` 命令。

## 快速开始

```bash
python -m unittest discover -s tests/industrial_v50 -t . -v
python scripts/validate_public_package.py
python -m industrial_v50.cli validate \
  --case examples/industrial_v50/synthetic_case.json
```

仓库自带的合成案例会返回：

```json
{"case_id":"SYNTHETIC-DEMO-001","command":"validate","status":"VALID"}
```

执行一次可丢弃的确定性运行：

```bash
RUN_ROOT="$(mktemp -d)/industrial-runs"
python -m industrial_v50.cli run \
  --case examples/industrial_v50/synthetic_case.json \
  --output-root "$RUN_ROOT" \
  --max-items 6
```

成功时，manifest 应显示 `COMPLETED`、不超过六个 fixture、`model_calls: 0` 与 `estimated_cost_usd: 0.0`。

## 验证证据

本地 release candidate 已在 Python 3.10 和 3.11 上完成验证：75 项测试全部通过，公开边界检查通过，仓库自带的合成案例完成了一次确定性运行，得到 2 个已接受 fixture、0 个拒绝、0 个重复、0 次模型调用和 0 预估费用。独立远程结果应以准确上传提交对应的 [GitHub CI](https://github.com/Offwhite-Del/threeyan-evolution-engine/actions/workflows/ci.yml) 为准；新审查分支刚上传时，默认分支 badge 可能仍代表旧提交。

## 安全边界

- 输入使用规范化 JSON 的 SHA-256 密封；
- Fact 必须引用已声明的 Evidence，Unknown 不能被自动改成事实；
- 每个合成样本只改变一个已声明变量；
- 给求解者的盲测输入与给审阅者的 Oracle 分开保存；
- 危险建议、答案泄漏、重复样本和存储越界会失败关闭；
- 审阅和权重变更采用追加式记录，并要求具名人工确认。

使用自己的脱敏案例前，请先阅读[运行说明](docs/industrial_v50/OPERATIONS.md)和[人工审阅指南](docs/industrial_v50/REVIEW_GUIDE.md)。

## 状态与限制

本仓库是从更大的私有研究代码库中抽取出的公开候选包，只包含有边界的 V50 核心和合成材料。测试通过只能证明公开合同按当前实现工作，不能证明现场正确、生产就绪或诊断准确。

研究回执的隐私、再分发和证据来源边界见[公开证据清单](docs/evidence/PUBLIC-EVIDENCE-MANIFEST.json)。

贡献前请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)；敏感问题请按 [SECURITY.md](SECURITY.md) 报告。项目使用 [MIT License](LICENSE)。
