<img alt="" src="custom_components/candy_casa/brand/icon.png" width="72" align="right">

# Candy Casa

[English](README.md) · **Português (Portugal)** · [Alterações](CHANGELOG.md)

Acompanha os ciclos da máquina de lavar roupa, da máquina de secar e da máquina da loiça no Home Assistant, sem medidores de consumo. Cada máquina tem dois sensores, **Estado** e **Progresso**.

**Home Assistant 2026.12 ou posterior** · [Versão de teste 0.1.5](https://github.com/nelsonamen/Candy-Casa/releases/tag/0.1.5)

## Instalação

[![Abrir Candy Casa no HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=nelsonamen&repository=Candy-Casa&category=integration) [![Adicionar Candy Casa ao Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=candy_casa)

1. Instala o Candy Casa no HACS com o primeiro botão.
2. Reinicia o Home Assistant.
3. Usa o segundo botão para adicionar a integração.

<details>
<summary>Marketplace e instalação manual</summary>

- **Marketplace** — Adiciona `https://github.com/nelsonamen/Candy-Casa` como repositório personalizado na categoria **Integração** e instala o Candy Casa.
- **Instalação manual** — Extrai o ZIP da versão e copia a pasta `custom_components/candy_casa` para `/config/custom_components/candy_casa`.

Em ambos os casos, continua no passo 2.

</details>

## Configuração

- **Lavar roupa · Simply-Fi local** — Com a máquina ligada, introduz o endereço IPv4 local e a chave de 16 caracteres. Se já tiveres uma entrada Simply-Fi compatível com o mesmo IP, podes optar por reutilizar a chave.
- **Secar roupa e lavar loiça · hOn** — Inicia sessão na tua conta hOn para descobrir as máquinas associadas.

Se usares as duas ligações, adiciona o Candy Casa uma vez para cada uma.

## Sensores

| Estado | Valor para automações | Progresso |
| --- | --- | --- |
| Desligada | `off` | 0% |
| Pronta | `ready` | 0% |
| A trabalhar | `running` | Estimativa até 99% |
| Em pausa | `paused` | Última estimativa disponível |
| Terminada | `finished` | 100% após confirmação |
| Erro | `error` | Desconhecido |

Quando há dados disponíveis, o sensor **Progresso** também mostra os minutos restantes (`remaining_minutes`) e a hora prevista de conclusão (`estimated_end`, em UTC).

---

[Guia de desenvolvimento](DEVELOPMENT.md) · [pyhon-revived](https://github.com/mmalolepszy/pyhon-revived)

Projeto independente, sem afiliação à Candy ou à Haier.
