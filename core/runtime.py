import asyncio
from aiogram import Bot, Dispatcher

from config.settings import get_settings
from services.logging_service import get_logger

logger = get_logger("SI_BOT_RUNTIME")


def create_runtime():
    settings = get_settings(require_token=True)

    if settings.owner_id <= 0:
        raise ValueError("A valid OWNER_ID is required")

    bot = Bot(token=settings.bot_token)
    dispatcher = Dispatcher()

    from handlers.start import router as start_router
    from handlers.help import router as help_router
    from handlers.language import router as language_router
    from handlers.verification import router as verification_router
    from handlers.download import router as download_router
    from handlers.audio_download import router as audio_download_router
    from handlers.settings import router as settings_router
    from handlers.main_menu import router as main_menu_router
    from handlers.password_access import router as password_router
    from handlers.group_management import router as group_management_router

    dispatcher.include_router(start_router)
    dispatcher.include_router(help_router)
    dispatcher.include_router(language_router)
    dispatcher.include_router(verification_router)
    dispatcher.include_router(audio_download_router)
    dispatcher.include_router(download_router)
    dispatcher.include_router(settings_router)
    dispatcher.include_router(main_menu_router)
    dispatcher.include_router(password_router)
    dispatcher.include_router(group_management_router)

    from middlewares.channel_guard import ChannelGuardMiddleware
    async def si_group_update_debug(handler, event, data):
        chat = getattr(event, "chat", None)
        if chat and chat.type in ("group", "supergroup"):
            members = getattr(event, "new_chat_members", None)
            print(
                f"[SI UPDATE DEBUG] chat={chat.id} "
                f"new_members={len(members or [])}"
            )
        return await handler(event, data)

    dispatcher.message.outer_middleware(si_group_update_debug)
    dispatcher.message.outer_middleware(ChannelGuardMiddleware())
    from middlewares.channel_guard import PasswordCallbackGuardMiddleware
    dispatcher.callback_query.outer_middleware(PasswordCallbackGuardMiddleware())

    from services.downloader.worker_service import DownloadWorkerPool
    from services.downloader.progress_service import TelegramProgressService
    from services.downloader.delivery_service import TelegramDownloadCoordinator
    from services.downloader.download_manager import recover_interrupted_jobs

    progress_service = TelegramProgressService(min_interval=1.8)
    coordinator = TelegramDownloadCoordinator(progress_service)

    worker_pool = DownloadWorkerPool(
        concurrency=2,
        db_path=settings.database_path,
        progress_callback=coordinator.handle_progress,
    )

    # Independent Audio runtime services and worker.
    from services.downloader.audio_worker_service import AudioDownloadWorkerPool
    from services.downloader.audio_progress_service import TelegramAudioProgressService
    from services.downloader.audio_delivery_service import TelegramAudioDownloadCoordinator
    from services.downloader.audio_job_manager import (
        initialize_audio_database,
        recover_interrupted_audio_jobs,
    )

    audio_progress_service = TelegramAudioProgressService(min_interval=1.8)
    audio_coordinator = TelegramAudioDownloadCoordinator(audio_progress_service)

    audio_worker_pool = AudioDownloadWorkerPool(
        concurrency=1,
        db_path=settings.database_path,
        progress_callback=audio_coordinator.handle_progress,
    )

    async def on_startup(**kwargs):
        from services.group_management_service import initialize_group_management_database
        await initialize_group_management_database()
        from services.password_service import initialize_password_database, get_password_status
        from aiogram.types import BotCommand, BotCommandScopeChat
        await initialize_password_database()
        try:
            await bot.set_my_commands([
                BotCommand(command='setpassword', description='Set global access password'),
                BotCommand(command='passwordstatus', description='View password protection status'),
                BotCommand(command='removepassword', description='Disable password protection'),
                BotCommand(command='resetunlocks', description='Reset all member unlocks'),
            ], scope=BotCommandScopeChat(chat_id=settings.owner_id))
        except Exception:
            logger.exception('Could not register Owner password commands')
        password_status = await get_password_status()
        if not password_status['configured']:
            try:
                await bot.send_message(
                    settings.owner_id,
                    '🔐 SI VIDEO DOWNLOADER — GLOBAL PASSWORD SETUP\\n\\n'
                    'প্রথমবার Password সেট করতে /setpassword লিখে নতুন Password পাঠাও।\\n'
                    'তুমি Password সেট না করা পর্যন্ত সাধারণ সদস্যরা বট ব্যবহার করতে পারবে না।'
                )
            except Exception:
                logger.exception('Could not notify Owner about password setup')
        from services.settings_service import initialize_settings_database
        logger.info("Initializing personal Settings database")
        await initialize_settings_database(settings.database_path)
        logger.info("Personal Settings database initialized")

        logger.info("Recovering interrupted Video jobs")
        recovered = await recover_interrupted_jobs(settings.database_path)
        logger.info("Interrupted Video jobs recovered: %s", recovered)

        logger.info("Initializing Audio job database")
        await initialize_audio_database(settings.database_path)

        recovered_audio = await recover_interrupted_audio_jobs(
            settings.database_path
        )
        logger.info("Interrupted Audio jobs recovered: %s", recovered_audio)

        await worker_pool.start()
        logger.info(
            "Video download worker pool started: %s workers",
            worker_pool.concurrency,
        )

        await audio_worker_pool.start()
        logger.info(
            "Audio download worker pool started: %s workers",
            audio_worker_pool.concurrency,
        )

    async def on_shutdown(**kwargs):
        logger.info("Stopping Audio download worker pool")
        await audio_worker_pool.stop()
        logger.info("Audio download worker pool stopped")

        logger.info("Stopping Video download worker pool")
        await worker_pool.stop()
        logger.info("Video download worker pool stopped")

    dispatcher.startup.register(on_startup)
    dispatcher.shutdown.register(on_shutdown)

    dispatcher["si_progress_service"] = progress_service
    dispatcher["si_download_coordinator"] = coordinator
    dispatcher["si_download_worker_pool"] = worker_pool

    dispatcher["si_audio_progress_service"] = audio_progress_service
    dispatcher["si_audio_coordinator"] = audio_coordinator
    dispatcher["si_audio_worker_pool"] = audio_worker_pool

    return bot, dispatcher, settings


async def run_bot():
    bot = None

    try:
        bot, dispatcher, settings = create_runtime()

        from services.verification.channel_service import initialize_channels
        await initialize_channels()

        logger.info("Connecting to Telegram Bot API")
        bot_info = await bot.get_me()

        logger.info(
            "Bot connected successfully: @%s",
            bot_info.username
        )

        logger.info("SI VIDEO DOWNLOADER polling started")

        await dispatcher.start_polling(
            bot,
            allowed_updates=sorted(set(dispatcher.resolve_used_update_types()) | {"chat_member"}),
            close_bot_session=False
        )

    except KeyboardInterrupt:
        logger.info("Bot stopped by keyboard interrupt")

    except Exception:
        logger.exception("Bot runtime failure")
        raise

    finally:
        if bot is not None:
            await bot.session.close()
            logger.info("Bot session closed")


def main():
    asyncio.run(run_bot())


if __name__ == "__main__":
    main()
