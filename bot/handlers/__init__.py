from aiogram import Router

from handlers.common import router as common_router
from handlers.keys import router as keys_router
from handlers.status import router as status_router
from handlers.admin import router as admin_router


def get_main_router() -> Router:
    root = Router(name="root")
    # Порядок важен: admin первым — чтобы админские callback'и не перехватывались user-роутерами
    root.include_router(admin_router)
    root.include_router(keys_router)
    root.include_router(status_router)
    root.include_router(common_router)
    return root
