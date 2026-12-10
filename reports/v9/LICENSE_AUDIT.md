# V9 license audit

Reference license state is based on repository root LICENSE files and GitHub metadata at the inspected commit. It is a research record, not legal advice.

| Source group | License evidence | Reuse decision |
|---|---|---|
| odhasu/tgbot, TonThong/BotTelegram, KHackerk, Tesulm, Arena-Lab/Automated-key-Bot | No root license / GitHub API license null | No source copied; ideas only. Tesulm archive was not extracted. |
| nexora, AiogramShopBot, interlumpen, JumpCodeFrog, kentzu, indmdevbots | MIT | License permits reuse with notices, but no code was selected as a compatible improvement. |
| Athroniaeth/keyshield | MIT | No reuse; BWD did not add its optional frameworks/hash dependencies. |
| mrtolkien/fastapi_simple_security | MIT | No reuse; query-key and single-server pattern did not improve current API boundary. |
| truongpv03/sepay | No license found | No reuse; separate signature-verification and amount correctness concerns. |
| SePayVN sepay-pg-node | MIT | No reuse; Node SDK and no approved BWD bank-payment use case. |
| SePayVN sepay-cli | Apache-2.0 | No reuse; operator CLI, not application dependency. |
| SePayVN sepay-skills | MIT | Guidance was inspected; no runtime code reused. |

No reference code, test, asset, dependency, or deployment file was copied into BWD. No THIRD_PARTY_NOTICES update is needed. Existing cryptography dependency was already declared before V9.
