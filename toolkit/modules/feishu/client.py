"""
飞书客户端
支持通过CLI和SDK两种方式与飞书交互
"""

import asyncio
import subprocess
import json
import logging
from typing import Optional, Dict, Any, List
from pathlib import Path

from .config import FeishuConfig
from .exceptions import FeishuError, FeishuAuthError, FeishuAPIError


class FeishuClient:
    """
    飞书客户端
    """

    def __init__(self, config: FeishuConfig = None):
        """
        初始化飞书客户端

        Args:
            config: 飞书配置，如果为None则使用默认配置
        """
        self.config = config or FeishuConfig()
        self._setup_logger()

        # 尝试导入SDK
        self._use_sdk = False
        try:
            import lark_oapi as lark
            self.lark = lark
            self._use_sdk = True
            self._setup_sdk_client()
        except ImportError:
            self.logger.warning("飞书SDK未安装，将使用CLI方式")
            self._use_sdk = False

    def _setup_logger(self):
        """设置日志"""
        self.logger = logging.getLogger('feishu')
        self.logger.setLevel(getattr(logging, self.config.log_level))

        if not self.logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)

    def _setup_sdk_client(self):
        """设置SDK客户端"""
        from lark_oapi.api.auth.v3 import (
            AppAccessTokenRequest,
            TenantAccessTokenRequest
        )

        # 创建客户端
        self.client = self.lark.Client.builder() \
            .app_id(self.config.app_id) \
            .app_secret(self.config.app_secret) \
            .log_level(self.config.log_level) \
            .build()

        self._app_access_token = None
        self._tenant_access_token = None

    # ========== 认证相关 ==========

    async def get_app_access_token(self) -> str:
        """获取应用访问令牌"""
        if self._use_sdk:
            return await self._get_app_access_token_sdk()
        else:
            return await self._get_app_access_token_cli()

    async def _get_app_access_token_sdk(self) -> str:
        """通过SDK获取应用访问令牌"""
        from lark_oapi.api.auth.v3 import AppAccessTokenRequest

        request = AppAccessTokenRequest.builder() \
            .app_id(self.config.app_id) \
            .app_secret(self.config.app_secret) \
            .build()

        response = await asyncio.to_thread(
            self.client.auth.v3.appAccessToken.create,
            request
        )

        if not response.success():
            raise FeishuAuthError(
                f"获取应用访问令牌失败: {response.code} {response.msg}"
            )

        self._app_access_token = response.data.app_access_token
        return self._app_access_token

    async def _get_app_access_token_cli(self) -> str:
        """通过CLI获取应用访问令牌"""
        cmd = [
            self.config.cli_path,
            'auth',
            'app',
            'token',
            '--app-id', self.config.app_id,
            '--app-secret', self.config.app_secret
        ]

        if self.config.cli_config_path:
            cmd.extend(['--config', self.config.cli_config_path])

        result = await self._run_cli_command(cmd)
        data = json.loads(result)

        if 'app_access_token' not in data:
            raise FeishuAuthError("CLI返回的数据中缺少app_access_token")

        self._app_access_token = data['app_access_token']
        return self._app_access_token

    async def get_tenant_access_token(self) -> str:
        """获取租户访问令牌"""
        if self._use_sdk:
            return await self._get_tenant_access_token_sdk()
        else:
            return await self._get_tenant_access_token_cli()

    async def _get_tenant_access_token_sdk(self) -> str:
        """通过SDK获取租户访问令牌"""
        from lark_oapi.api.auth.v3 import TenantAccessTokenRequest

        request = TenantAccessTokenRequest.builder() \
            .app_id(self.config.app_id) \
            .app_secret(self.config.app_secret) \
            .build()

        response = await asyncio.to_thread(
            self.client.auth.v3.tenantAccessToken.create,
            request
        )

        if not response.success():
            raise FeishuAuthError(
                f"获取租户访问令牌失败: {response.code} {response.msg}"
            )

        self._tenant_access_token = response.data.tenant_access_token
        return self._tenant_access_token

    async def _get_tenant_access_token_cli(self) -> str:
        """通过CLI获取租户访问令牌"""
        cmd = [
            self.config.cli_path,
            'auth',
            'tenant',
            'token',
            '--app-id', self.config.app_id,
            '--app-secret', self.config.app_secret
        ]

        if self.config.cli_config_path:
            cmd.extend(['--config', self.config.cli_config_path])

        result = await self._run_cli_command(cmd)
        data = json.loads(result)

        if 'tenant_access_token' not in data:
            raise FeishuAuthError("CLI返回的数据中缺少tenant_access_token")

        self._tenant_access_token = data['tenant_access_token']
        return self._tenant_access_token

    # ========== CLI命令执行 ==========

    async def _run_cli_command(self, cmd: List[str]) -> str:
        """
        执行CLI命令

        Args:
            cmd: 命令列表

        Returns:
            命令输出
        """
        self.logger.debug(f"执行CLI命令: {' '.join(cmd)}")

        # 使用Windows下的.cmd文件
        if cmd[0] == self.config.cli_path:
            cmd[0] = self.config.cli_executable

        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                text=True
            )

            stdout, stderr = await process.communicate()

            if process.returncode != 0:
                error_msg = stderr.strip() or "命令执行失败"
                raise FeishuError(f"CLI命令执行失败: {error_msg}")

            return stdout.strip()

        except FileNotFoundError:
            raise FeishuError(f"飞书CLI未找到: {self.config.cli_executable}")
        except Exception as e:
            raise FeishuError(f"执行CLI命令时出错: {str(e)}")

    # ========== API请求 ==========

    async def request(
        self,
        method: str,
        path: str,
        data: Dict[str, Any] = None,
        params: Dict[str, Any] = None,
        headers: Dict[str, str] = None
    ) -> Dict[str, Any]:
        """
        发送API请求

        Args:
            method: HTTP方法
            path: API路径
            data: 请求体数据
            params: 查询参数
            headers: 请求头

        Returns:
            响应数据
        """
        import aiohttp

        url = f"{self.config.api_base_url}{path}"

        # 获取访问令牌
        token = await self.get_tenant_access_token()

        # 设置请求头
        request_headers = {
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json',
            'User-Agent': self.config.user_agent,
        }

        if headers:
            request_headers.update(headers)

        # 发送请求
        async with aiohttp.ClientSession() as session:
            async with session.request(
                method=method,
                url=url,
                json=data,
                params=params,
                headers=request_headers,
                timeout=aiohttp.ClientTimeout(total=self.config.timeout),
                ssl=self.config.verify_ssl
            ) as response:
                result = await response.json()

                if response.status >= 400:
                    raise FeishuAPIError(
                        message=result.get('msg', '请求失败'),
                        code=response.status,
                        data=result
                    )

                return result

    # ========== 便捷方法 ==========

    async def get(self, path: str, params: Dict[str, Any] = None) -> Dict[str, Any]:
        """GET请求"""
        return await self.request('GET', path, params=params)

    async def post(self, path: str, data: Dict[str, Any] = None) -> Dict[str, Any]:
        """POST请求"""
        return await self.request('POST', path, data=data)

    async def put(self, path: str, data: Dict[str, Any] = None) -> Dict[str, Any]:
        """PUT请求"""
        return await self.request('PUT', path, data=data)

    async def delete(self, path: str) -> Dict[str, Any]:
        """DELETE请求"""
        return await self.request('DELETE', path)

    # ========== 工具方法 ==========

    def is_using_sdk(self) -> bool:
        """是否使用SDK"""
        return self._use_sdk

    def get_config(self) -> FeishuConfig:
        """获取配置"""
        return self.config
