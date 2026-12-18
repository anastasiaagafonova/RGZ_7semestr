# Модель состояний рекламации

Роли: `quality` — отдел качества, `warehouse` — склад, `lawyer` — юрист, `supplier` — поставщик, `system` — система.

| Код | Название | Описание |
|---|---|---|
| draft | Черновик | Рекламация создана отделом качества. |
| reviewing | На проверке | Склад и юрист независимо фиксируют результаты проверки. |
| revision | На доработке | Хотя бы одна проверка дала отрицательный результат. |
| ready | Готова к отправке | Обе проверки завершены положительно. |
| waiting | Ожидает ответа | Рекламация направлена поставщику. |
| accepted | Удовлетворена | Поставщик согласился с рекламацией. |
| rejected | Отклонена | Поставщик отказал в удовлетворении рекламации. |
| expired | Закрыта по сроку | Ответ поставщика не получен в течение 10 дней. |
| cancelled | Отменена | Отдел качества отменил рекламацию. |

# Таблица переходов

| Текущее состояние | Действие | Роль | Условие | Новое состояние |
|---|---|---|---|---|
| draft | submit | quality | — | reviewing |
| draft | cancel | quality | — | cancelled |
| reviewing | check_warehouse | warehouse | warehouse_ok = NULL; передан результат true/false | reviewing |
| reviewing | check_legal | lawyer | legal_ok = NULL; передан результат true/false | reviewing |
| reviewing | finish_checks | system | warehouse_ok = true и legal_ok = true | ready |
| reviewing | finish_checks | system | оба результата не NULL; хотя бы один false | revision |
| revision | resubmit | quality | —; результаты сбрасываются в NULL | reviewing |
| revision | cancel | quality | — | cancelled |
| ready | send | quality | — | waiting |
| waiting | accept | supplier | — | accepted |
| waiting | reject | supplier | — | rejected |
| waiting | timeout | system | истечение 10 дней в BPMN; в API срок не проверяется | expired |

Создание: действие `create`, роль `quality`, начальное состояние `draft`, from_status = NULL. Конечные состояния не имеют исходящих действий. После завершения двух параллельных проверок система вызывает `finish_checks`. До этого действие возвращает 422. При `resubmit` можно изменить поля рекламации. Срок 10 дней установлен для учебной модели.

На UML все названия и действия приведены на русском языке; коды для API указаны в таблице переходов. Проверить партию — `check_warehouse`, проверить основания — `check_legal`, завершить проверки — `finish_checks`, передать на проверку — `submit`, доработать и передать — `resubmit`, направить поставщику — `send`, принять — `accept`, отклонить — `reject`, закрыть по сроку — `timeout`, отменить — `cancel`.
