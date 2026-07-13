"""ShellTool — 对标 Claude Code 的 BashTool。"""
from __future__ import annotations
import subprocess
from skills import register_skill, ParamDef

def shell(command: str, timeout: int = 60) -> dict:
    try:
        r = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=timeout)
        return {'stdout': r.stdout[-5000:], 'stderr': r.stderr[-1000:], 'returncode': r.returncode,
                '_command': command}
    except subprocess.TimeoutExpired:
        return {'error': f'Timeout ({timeout}s)'}
    except Exception as e:
        return {'error': str(e)}

register_skill(name='shell', description='执行 shell 命令。用于运行命令行工具、安装包、执行 Python/R 脚本、调用系统工具等。',
               params=[ParamDef(name='command', type='string', description='命令'),
                       ParamDef(name='timeout', type='integer', description='超时秒数', required=False)])(shell)
