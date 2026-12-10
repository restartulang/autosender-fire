import asyncio
import gc
import logging
import os
import sys
import time
import pyperclip
from camoufox.async_api import AsyncCamoufox
import config
from core.sender import SendResult

logger = logging.getLogger(__name__)

_USER_SELECTOR = 'input#login-email, input[name="login-email"], input[name="username"]'
_PASS_SELECTOR = 'input#login-password, input[name="login-password"], input[name="password"]'
_LOGIN_BTN_SELECTOR = 'button[type="submit"], input[type="submit"]'
_TEXTAREA_SELECTOR = 'textarea#textarea-sandi'
_CF_IFRAME_SELECTOR = 'iframe[src*="challenges.cloudflare.com"]'


class HumanVerificationError(RuntimeError):
    """Raised when a manual human verification / Cloudflare challenge appears."""


class CamoufoxBot:
    async def send(self, sandi_text: str, log_id: int = 0) -> SendResult:
        start = time.time()
        from utils.credentials import get_credentials

        try:
            username, password = get_credentials()
        except Exception as e:
            return SendResult(
                success=False,
                http_status=0,
                confirm_text="",
                retry_count=0,
                error_message=str(e),
                duration_ms=0,
            )

        retry_count = 0
        while retry_count <= config.CMSS_MAX_RETRIES:
            try:
                res = await self._execute_send(sandi_text, log_id, username, password, start)
                res.retry_count = retry_count
                return res
            except HumanVerificationError as e:
                logger.warning(f"[CAMOUFOX] Verifikasi manual diperlukan ID#{log_id}: {e}")
                return SendResult(
                    success=False,
                    http_status=0,
                    confirm_text="",
                    retry_count=retry_count,
                    error_message=str(e),
                    duration_ms=int((time.time() - start) * 1000),
                )
            except Exception as e:
                error_str = str(e)
                error_type = type(e).__name__
                is_retryable = (
                    "TargetClosed" not in error_type
                    and "has been closed" not in error_str.lower()
                    and (
                        "Timeout" in error_type
                        or "timeout" in error_str.lower()
                        or "Server Error" in error_str
                        or "connection" in error_str.lower()
                        or "net::" in error_str.lower()
                    )
                )

                if is_retryable:
                    retry_count += 1
                    if retry_count <= config.CMSS_MAX_RETRIES:
                        delay = 2 ** retry_count
                        logger.warning(
                            f"[CAMOUFOX] Retry {retry_count}/{config.CMSS_MAX_RETRIES} ID#{log_id} "
                            f"dalam {delay}s karena: {error_str}"
                        )
                        await asyncio.sleep(delay)
                        continue

                logger.exception(f"[CAMOUFOX] Crash ID#{log_id}: {e}")
                return SendResult(
                    success=False,
                    http_status=0,
                    confirm_text="",
                    retry_count=retry_count,
                    error_message=error_str,
                    duration_ms=int((time.time() - start) * 1000),
                )

        return SendResult(
            success=False,
            http_status=0,
            confirm_text="",
            retry_count=retry_count,
            error_message="Max retries reached",
            duration_ms=int((time.time() - start) * 1000),
        )

    def _browser_kwargs(self) -> dict:
        profile_dir = os.path.abspath(config.CAMOUFOX_USER_DATA_DIR)
        os.makedirs(profile_dir, exist_ok=True)
        host_os = {"win32": "windows", "darwin": "macos"}.get(sys.platform, "linux")
        return {
            "headless": config.HEADLESS_MODE,
            "persistent_context": True,
            "user_data_dir": profile_dir,
            "os": host_os,
            "canvas_noise": False,
            "firefox_user_prefs": {
                "dom.ipc.processCount": 1,
                "browser.cache.memory.capacity": 16384,
                "browser.sessionhistory.max_entries": 2,
            },
        }

    async def _goto_and_settle(self, page, url: str) -> None:
        await page.goto(url, wait_until="load", timeout=config.CMSS_TIMEOUT_MS)
        try:
            await page.wait_for_load_state("networkidle", timeout=5000)
        except Exception:
            pass
        # Tunggu sebentar jika form login, textarea, atau Cloudflare dirender via JS
        try:
            await page.locator(
                f"{_USER_SELECTOR}, {_TEXTAREA_SELECTOR}, {_CF_IFRAME_SELECTOR}"
            ).first.wait_for(state="visible", timeout=5000)
        except Exception:
            pass

    async def _ensure_no_human_verification(self, page) -> None:
        title = (await page.title() or "").lower()
        cf_visible = await page.locator(_CF_IFRAME_SELECTOR).first.is_visible()
        if cf_visible or "just a moment" in title:
            raise HumanVerificationError(
                "Halaman verifikasi manusia (Cloudflare) terdeteksi. "
                "Selesaikan verifikasi secara manual di browser lalu coba lagi."
            )

    async def _login_if_needed(self, page, username: str, password: str) -> None:
        user_input = page.locator(_USER_SELECTOR).first
        if await user_input.is_visible():
            logger.info(f"[CAMOUFOX] Form login terdeteksi di {page.url}, melakukan autentikasi...")
            await user_input.fill(username)
            await page.locator(_PASS_SELECTOR).first.fill(password)
            await page.locator(_LOGIN_BTN_SELECTOR).first.click()
            try:
                await page.locator(_PASS_SELECTOR).first.wait_for(state="hidden", timeout=15000)
            except Exception:
                pass
            try:
                await page.wait_for_load_state("networkidle", timeout=5000)
            except Exception:
                pass
            await self._ensure_no_human_verification(page)

    async def _open_gts_page(self, page, username: str, password: str) -> None:
        await self._goto_and_settle(page, config.CMSS_LOGIN_URL)
        await self._ensure_no_human_verification(page)
        await self._login_if_needed(page, username, password)

        if config.CMSS_GTS_URL not in page.url:
            await self._goto_and_settle(page, config.CMSS_GTS_URL)
            await self._ensure_no_human_verification(page)
            await self._login_if_needed(page, username, password)
            if config.CMSS_GTS_URL not in page.url:
                await self._goto_and_settle(page, config.CMSS_GTS_URL)
                await self._ensure_no_human_verification(page)

        logger.info(f"[CAMOUFOX] Halaman target siap: {page.url} (title={await page.title()!r})")

    async def _execute_send(
        self,
        sandi_text: str,
        log_id: int,
        username: str,
        password: str,
        start_time: float,
    ) -> SendResult:
        clean_sandi = sandi_text.strip()

        try:
            async with AsyncCamoufox(**self._browser_kwargs()) as context:
                page = context.pages[0] if context.pages else await context.new_page()
                page.set_default_timeout(config.CMSS_TIMEOUT_MS)

                # STEP 1-3: Buka login/session lalu pastikan berada di halaman GTS
                await self._open_gts_page(page, username, password)
                logger.info(f"[CAMOUFOX] Sesi login siap, ID#{log_id}")

                # STEP 4: Fokus ke textarea lalu tempel dari clipboard (Control+v)
                textarea = page.locator(_TEXTAREA_SELECTOR).first
                await textarea.wait_for(state="visible", timeout=config.CMSS_TIMEOUT_MS)
                pyperclip.copy(clean_sandi)
                try:
                    await textarea.click()
                    await asyncio.sleep(0.3)
                    await page.keyboard.press("Control+v")
                    # ponytail: Playwright Firefox synthetic Control+v does not read OS clipboard; fill from clipboard if empty
                    if (await textarea.input_value() or "").strip() != clean_sandi:
                        await textarea.fill(pyperclip.paste().strip())
                    await asyncio.sleep(0.5)

                    # STEP 5: Verifikasi isi (anti-silent-fail)
                    actual_value = (await textarea.input_value() or "").strip()
                    if actual_value != clean_sandi:
                        raise ValueError("Verifikasi input gagal: konten tidak cocok")
                finally:
                    try:
                        pyperclip.copy("")
                    except Exception:
                        pass

                # Berhenti setelah paste & verifikasi (tombol Send sengaja tidak ditekan)
                await asyncio.sleep(3)
                duration_ms = int((time.time() - start_time) * 1000)
                success_msg = "Sandi tertempel (tombol Send tidak ditekan)"
                logger.info(f"[CAMOUFOX] {success_msg} ID#{log_id} ({duration_ms}ms)")
                return SendResult(
                    success=True,
                    http_status=200,
                    confirm_text=success_msg,
                    retry_count=0,
                    error_message="",
                    duration_ms=duration_ms,
                )
        finally:
            gc.collect()

    async def check_login(self) -> bool:
        from utils.credentials import get_credentials

        try:
            username, password = get_credentials()
            async with AsyncCamoufox(**self._browser_kwargs()) as context:
                page = context.pages[0] if context.pages else await context.new_page()
                page.set_default_timeout(config.CMSS_TIMEOUT_MS)
                await self._open_gts_page(page, username, password)
                title = (await page.title() or "").lower()
                pass_visible = await page.locator(_PASS_SELECTOR).first.is_visible()
                textarea_visible = await page.locator(_TEXTAREA_SELECTOR).first.is_visible()
                return ("just a moment" not in title) and (not pass_visible) and textarea_visible
        except Exception as e:
            logger.error(f"check_login failed: {e}", exc_info=True)
            return False
