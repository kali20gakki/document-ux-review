import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / "scripts" / "render_report_html.py"


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


class RenderReportHtmlCliTests(unittest.TestCase):
    def run_renderer(
        self,
        report_text: str,
        *,
        scenario_dir_name: str,
        write_invalid_json: bool = False,
    ) -> tuple[subprocess.CompletedProcess[str], Path]:
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        root = Path(temp_dir.name)

        repo_root = root / "repo"
        write_text(repo_root / "README.md", "# Demo Repo\n\nhello\n")

        run_dir = root / scenario_dir_name / "run-1"
        write_text(run_dir / "outputs" / "report.md", report_text)
        write_text(run_dir / "outputs" / "transcript.md", "")
        if write_invalid_json:
            write_text(run_dir / "grading.json", "{invalid json")
            write_text(root / "eval_metadata.json", "{invalid json")

        output_path = root / "out" / "report.html"
        result = subprocess.run(
            [
                sys.executable,
                str(SCRIPT_PATH),
                "--run-dir",
                str(run_dir),
                "--repo-root",
                str(repo_root),
                "--output",
                str(output_path),
                "--title",
                "文档体验审查报告",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        return result, output_path

    def test_cli_handles_empty_issue_table_and_invalid_json(self) -> None:
        report_text = textwrap.dedent(
            """
            # 文档体验审查报告

            ## 1. 审查对象
            - 仓库：https://example.com/demo
            - 审查时间：2026-03-24

            ## 2. 总体评分与结论
            - 总体评分：`88/100`
            - 是否按文档走通：部分走通
            - 总体评价：主流程大体可理解，但问题概览为空。
            - 主要风险：
            1. 报告可能缺少已归档的问题概览。

            ## 3. 体验流程图
            | 步骤 | 文档依据 | 预期动作 | 状态 | 现象 / 结果 | 阻塞原因或成功依据 | 严重程度 |
            | --- | --- | --- | --- | --- | --- | --- |
            | 1 | README.md:1 | 打开 README | OK | 成功读取首页说明 | 已能看到安装入口 | 低 |

            ## 5. 关键问题概览
            | ID | 严重程度 | 分类 | 文档位置 | 问题简述 |
            | --- | --- | --- | --- | --- |
            """
        ).strip()

        result, output_path = self.run_renderer(
            report_text,
            scenario_dir_name="eval-empty-issues",
            write_invalid_json=True,
        )

        self.assertEqual(result.returncode, 0, msg=result.stderr)
        self.assertTrue(output_path.exists())

        index_html = output_path.read_text(encoding="utf-8")
        self.assertIn("未识别关键问题", index_html)
        self.assertIn("场景目录", index_html)

        scenario_pages = list(output_path.parent.glob("scenario-1-*.html"))
        self.assertEqual(len(scenario_pages), 1)

    def test_cli_falls_back_to_detailed_issue_title_when_issue_row_is_incomplete(self) -> None:
        report_text = textwrap.dedent(
            """
            # 文档体验审查报告

            ## 1. 审查对象
            - 仓库：https://example.com/demo

            ## 2. 总体评分与结论
            - 总体评分：`61/100`
            - 是否按文档走通：未走通
            - 总体评价：问题表缺列，但详细问题仍然可用。

            ## 3. 体验流程图
            | 步骤 | 文档依据 | 预期动作 | 状态 | 现象 / 结果 | 阻塞原因或成功依据 | 严重程度 |
            | --- | --- | --- | --- | --- | --- | --- |
            | 1 | README.md:1 | 执行安装命令 | 阻塞 | 环境说明缺失 | 新手无法判断 Python 版本要求 | 阻塞 |

            ## 5. 关键问题概览
            | ID | 严重程度 | 分类 | 文档位置 | 问题简述 |
            | --- | --- | --- | --- | --- |
            | ISSUE-01 | 阻塞 |

            ## 6. 详细问题

            ### README 未说明 Python 版本
            - 严重程度：阻塞
            - 分类：完整性
            - 文档位置：README.md:1
            - 实际现象：安装命令执行前无法判断应该使用哪个 Python 版本。
            - 影响分析：新手会在环境准备阶段直接停住。
            - 修改建议：在安装步骤前明确最小 Python 版本和验证命令。
            """
        ).strip()

        result, output_path = self.run_renderer(
            report_text, scenario_dir_name="eval-incomplete-issue-row"
        )

        self.assertEqual(result.returncode, 0, msg=result.stderr)
        self.assertTrue(output_path.exists())

        index_html = output_path.read_text(encoding="utf-8")
        self.assertIn("README 未说明 Python 版本", index_html)
        self.assertIn("未走通", index_html)


if __name__ == "__main__":
    unittest.main()
