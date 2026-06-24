"""
渠道模块 - 包含渠道处理相关的所有组件
"""

from .step_registry import StepRegistry, register_step, register_method
from .element_finder import ElementFinder
from .steps.base import BaseStep, StepResult
from .steps.account_steps import (
    ClickChangeButtonStep,
    ClickClearButtonStep,
    ClickBatchSearchStep,
    InputAccountsStep,
    ClickSearchStep,
    SelectAccountsStep,
    ClickConfirmStep
)
from .steps.product_steps import (
    ClickAssociateProductStep,
    DramaConfigStep
)
from .steps.material_steps import (
    AddCustomMaterialStep,
    ClickSubmitStep,
    ClickShuffleStep,
    ClickFirstConfirmStep,
    ClickTableShuffleStep,
    ClickGeneratePreviewStep
)

__all__ = [
    'StepRegistry',
    'register_step',
    'register_method',
    'ElementFinder',
    'BaseStep',
    'StepResult',
    'ClickChangeButtonStep',
    'ClickClearButtonStep',
    'ClickBatchSearchStep',
    'InputAccountsStep',
    'ClickSearchStep',
    'SelectAccountsStep',
    'ClickConfirmStep',
    'ClickAssociateProductStep',
    'DramaConfigStep',
    'AddCustomMaterialStep',
    'ClickSubmitStep',
    'ClickShuffleStep',
    'ClickFirstConfirmStep',
    'ClickTableShuffleStep',
    'ClickGeneratePreviewStep'
]
