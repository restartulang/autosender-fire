from abc import ABC, abstractmethod
from dataclasses import dataclass
import asyncio
import config

@dataclass
class SendResult:
    success: bool
    http_status: int
    confirm_text: str
    retry_count: int
    error_message: str
    duration_ms: int

class BaseSender(ABC):
    @abstractmethod
    async def send(self, sandi_text: str, log_id: int = 0) -> SendResult:
        pass

    async def send_batch(self, items: list[dict]) -> list[SendResult]:
        return [await self.send(it['isi_sandi'], log_id=it['id']) for it in items]
        
    @abstractmethod
    async def health_check(self) -> bool:
        pass

class TesterSender(BaseSender):
    async def send(self, sandi_text: str, log_id: int = 0) -> SendResult:
        await asyncio.sleep(2)
        return SendResult(
            success=True, 
            http_status=200, 
            confirm_text='[SIMULASI] Berhasil', 
            retry_count=0, 
            error_message='', 
            duration_ms=2000
        )
        
    async def health_check(self) -> bool:
        return True

class CamoufoxSender(BaseSender):
    def __init__(self):
        from automation.camoufox_bot import CamoufoxBot
        self.bot = CamoufoxBot()
        
    async def send(self, sandi_text: str, log_id: int = 0) -> SendResult:
        return await self.bot.send(sandi_text, log_id)

    async def send_batch(self, items: list[dict]) -> list[SendResult]:
        return await self.bot.send_batch(items)
        
    async def health_check(self) -> bool:
        return await self.bot.check_login()

class SenderFactory:
    @staticmethod
    def create() -> BaseSender:
        if config.SENDER_MODE == 'camoufox':
            return CamoufoxSender()
        return TesterSender()
