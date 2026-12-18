from fastapi import HTTPException


#общий класс состояния
class State:
    actions = {}

    def available(self, role):
        return [action for action, owner in self.actions.items() if owner == role]

    def execute(self, claim, action, role, data):
        if action not in self.actions:
            raise HTTPException(409, 'Действие недоступно в текущем состоянии')
        if self.actions[action] != role:
            raise HTTPException(403, 'Роль не имеет права на действие')
        fields = data.model_dump(exclude_unset=True, exclude={'comment'})
        allowed = {
            'resubmit': {'supplier', 'product', 'batch', 'quantity', 'amount', 'defect'},
            'check_warehouse': {'warehouse_ok'},
            'check_legal': {'legal_ok'},
        }.get(action, set())
        if set(fields) - allowed or any(v is None for v in fields.values()):
            raise HTTPException(422, 'Недопустимые или пустые поля действия')
        getattr(self, action)(claim, fields)

    def cancel(self, claim, fields):
        claim['status'] = 'cancelled'

    def start_review(self, claim):
        claim['warehouse_ok'] = None
        claim['legal_ok'] = None
        claim['status'] = 'reviewing'


#начальное состояние
class Draft(State):
    actions = {'submit': 'quality', 'cancel': 'quality'}

    def submit(self, claim, fields):
        self.start_review(claim)


#параллельная проверка склада и юриста
class Reviewing(State):
    actions = {'check_warehouse': 'warehouse', 'check_legal': 'lawyer',
               'finish_checks': 'system'}

    def check_warehouse(self, claim, fields):
        if claim['warehouse_ok'] is not None or 'warehouse_ok' not in fields:
            raise HTTPException(422, 'Укажите результат первой проверки склада')
        claim['warehouse_ok'] = fields['warehouse_ok']

    def check_legal(self, claim, fields):
        if claim['legal_ok'] is not None or 'legal_ok' not in fields:
            raise HTTPException(422, 'Укажите результат первой проверки юриста')
        claim['legal_ok'] = fields['legal_ok']

    def finish_checks(self, claim, fields):
        if claim['warehouse_ok'] is None or claim['legal_ok'] is None:
            raise HTTPException(422, 'Не завершены обе проверки')
        claim['status'] = 'ready' if claim['warehouse_ok'] and claim['legal_ok'] else 'revision'


#доработка и повторная отправка
class Revision(State):
    actions = {'resubmit': 'quality', 'cancel': 'quality'}

    def resubmit(self, claim, fields):
        for name, value in fields.items():
            claim[name] = value
        self.start_review(claim)


class Ready(State):
    actions = {'send': 'quality'}

    def send(self, claim, fields):
        claim['status'] = 'waiting'


#ожидание ответа поставщика
class Waiting(State):
    actions = {'accept': 'supplier', 'reject': 'supplier', 'timeout': 'system'}

    def accept(self, claim, fields):
        claim['status'] = 'accepted'

    def reject(self, claim, fields):
        claim['status'] = 'rejected'

    def timeout(self, claim, fields):
        claim['status'] = 'expired'


#конечные состояния без действий
class Accepted(State):
    pass


class Rejected(State):
    pass


class Expired(State):
    pass


class Cancelled(State):
    pass


STATES = {
    'draft': Draft, 'reviewing': Reviewing, 'revision': Revision,
    'ready': Ready, 'waiting': Waiting, 'accepted': Accepted,
    'rejected': Rejected, 'expired': Expired, 'cancelled': Cancelled,
}
