"""Die Schulranzen-Checkliste als Home-Assistant-Todo-Liste."""

from __future__ import annotations

from homeassistant.components.todo import (
    TodoItem,
    TodoItemStatus,
    TodoListEntity,
    TodoListEntityFeature,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import MorgenCoordinator
from .entity import MorgenEntity


async def async_setup_entry(
    hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([ChecklistTodo(entry.runtime_data)])


class ChecklistTodo(MorgenEntity, TodoListEntity):
    """Dauerhafte Punkte, Stundenplan-Punkte und einmalige Punkte in einer Liste."""

    _attr_icon = "mdi:bag-personal-outline"
    _attr_supported_features = (
        TodoListEntityFeature.CREATE_TODO_ITEM
        | TodoListEntityFeature.UPDATE_TODO_ITEM
        | TodoListEntityFeature.DELETE_TODO_ITEM
    )

    def __init__(self, coordinator: MorgenCoordinator) -> None:
        super().__init__(coordinator, "checklist")

    @property
    def todo_items(self) -> list[TodoItem]:
        return [
            TodoItem(
                uid=item["id"],
                summary=item["text"],
                status=TodoItemStatus.COMPLETED
                if item["checked"]
                else TodoItemStatus.NEEDS_ACTION,
                description=f"Stundenplan: {item['reason']}" if item["reason"] else None,
            )
            for item in self.coordinator.data.items
        ]

    async def async_create_todo_item(self, item: TodoItem) -> None:
        # Neue Punkte gelten einmalig für den angezeigten Tag.
        new_id = await self.coordinator.async_add_oneoff(item.summary or "")
        if item.status == TodoItemStatus.COMPLETED:
            await self.coordinator.async_set_checked(new_id, True)

    async def async_update_todo_item(self, item: TodoItem) -> None:
        current = next(
            (i for i in self.coordinator.data.items if i["id"] == item.uid), None
        )
        if current is None:
            raise ServiceValidationError(f"Unbekannter Eintrag: {item.uid}")
        if item.summary and item.summary != current["text"]:
            if current["kind"] != "once":
                raise ServiceValidationError(
                    "Nur einmalige Punkte lassen sich umbenennen. Dauerhafte Punkte "
                    "und Regeln werden in den Integrations-Optionen gepflegt."
                )
            await self.coordinator.async_rename_oneoff(item.uid, item.summary)
        if item.status is not None:
            await self.coordinator.async_set_checked(
                item.uid, item.status == TodoItemStatus.COMPLETED
            )

    async def async_delete_todo_items(self, uids: list[str]) -> None:
        for uid in uids:
            if not uid.startswith("once:"):
                raise ServiceValidationError(
                    "Nur einmalige Punkte lassen sich löschen. Dauerhafte Punkte "
                    "und Regeln werden in den Integrations-Optionen gepflegt."
                )
        for uid in uids:
            await self.coordinator.async_remove_oneoff(uid)
