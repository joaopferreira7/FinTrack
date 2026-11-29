"""
Mensagens padrão do Marshmallow em pt-BR.

Elas chegam direto à tela ("Criar conta" mostra o texto do campo `erro`),
e a biblioteca só as traz em inglês. Os campos copiam o dicionário ao serem
instanciados, então este módulo precisa ser importado antes de qualquer
schema ser definido — `app/schemas/base.py` cuida disso.
"""
from marshmallow import fields, validate

_NUMERO_ESPECIAL = "Valores numéricos especiais (NaN ou infinito) não são aceitos."

_CAMPOS = {
    fields.Field: {
        "required":         "Campo obrigatório.",
        "null":             "O campo não pode ser nulo.",
        "validator_failed": "Valor inválido.",
    },
    fields.String:   {"invalid": "Texto inválido.", "invalid_utf8": "Texto com codificação inválida."},
    fields.Number:   {"invalid": "Número inválido.", "too_large": "Número grande demais."},
    fields.Integer:  {"invalid": "Número inteiro inválido."},
    fields.Float:    {"special": _NUMERO_ESPECIAL},
    fields.Boolean:  {"invalid": "Valor booleano inválido."},
    fields.DateTime: {"invalid": "Data e hora inválidas."},
    fields.Date:     {"invalid": "Data inválida."},
    fields.Email:    {"invalid": "Formato de e-mail inválido."},
    fields.List:     {"invalid": "Lista inválida."},
    fields.Mapping:  {"invalid": "Objeto inválido."},
    fields.Nested:   {"type": "Tipo inválido."},
}

for _classe, _mensagens in _CAMPOS.items():
    _classe.default_error_messages = {**_classe.default_error_messages, **_mensagens}

validate.Email.default_message = "Formato de e-mail inválido."
validate.OneOf.default_message = "Escolha uma destas opções: {choices}."

validate.Length.message_min   = "O tamanho mínimo é {min}."
validate.Length.message_max   = "O tamanho máximo é {max}."
validate.Length.message_all   = "O tamanho deve ficar entre {min} e {max}."
validate.Length.message_equal = "O tamanho deve ser {equal}."

validate.Range.message_min = "O valor deve ser {min_op} {{min}}."
validate.Range.message_max = "O valor deve ser {max_op} {{max}}."
validate.Range.message_all = "O valor deve ser {min_op} {{min}} e {max_op} {{max}}."
validate.Range.message_gte = "maior ou igual a"
validate.Range.message_gt  = "maior que"
validate.Range.message_lte = "menor ou igual a"
validate.Range.message_lt  = "menor que"
