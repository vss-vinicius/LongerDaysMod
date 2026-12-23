# LongerDaysMod

**Mais 12 minutos por dia para seus Sims.** Na velocidade normal, um dia de 24 horas em *The Sims 4* passa de 36 para **48 minutos reais**. Dá tempo de preparar o café, cuidar da horta ou conversar com a família antes do trabalho.

**[↓ Baixar o mod 1.2 para PC](https://github.com/vss-vinicius/LongerDaysMod/raw/refs/tags/v1.2/LongerDaysMod.ts4script)** · [Pacote completo em ZIP](https://github.com/vss-vinicius/LongerDaysMod/releases/download/v1.2/LongerDaysMod_v1.2.zip) · [Página do mod](https://vss-vinicius.github.io/LongerDaysMod/) · [Relatar um problema](https://github.com/vss-vinicius/LongerDaysMod/issues)

O primeiro link baixa o arquivo `LongerDaysMod.ts4script` pronto para instalar. O ZIP é opcional e inclui o mesmo arquivo, as instruções, o código-fonte e os testes.

## O que muda no jogo

| Velocidade do jogo | Dia sem o mod | Dia com o mod |
| :--- | ---: | ---: |
| 1 · Normal | 36 min | **48 min** |
| 2 · Rápida | 12 min | **16 min** |
| 3 · Ultrarrápida | cerca de 5 min 09 s | **cerca de 6 min 51 s** |

Valores de referência sem pausas, carregamentos ou mudanças de velocidade. Na velocidade 1, **uma hora Sim dura dois minutos reais**.

- **Todos os saves.** O mod entra em ação ao carregar uma partida nova ou existente. O nome do save pode ser qualquer um.
- **Calendário corrigido na 1.2.** O relógio mantém a mesma unidade que o jogo usa para calcular compromissos. Uma aula de segunda-feira das 08h às 15h conserva esse intervalo. A correção vale também para a agenda semanal, os horários de trabalho, as aulas da faculdade, os avisos e o despertar antes de compromissos.
- **Ações do dia a dia.** O mod compensa os temporizadores, as taxas de progresso e as esperas de animação para manter a duração real das ações. Trajetos, decisões autônomas e a reprodução visual dos movimentos podem variar.
- **Som e imagem nas telas.** O mod retira o silenciamento automático nas velocidades 2 e 3 e mantém a correção do borrão. O ajuste vale para TVs, telões e outras telas compatíveis, mesmo quando o vídeo começa em 1x. Ele preserva a pausa, o volume do jogo e os vídeos já silenciosos na velocidade normal. O jogo ainda controla o ritmo final do clipe.

## Como instalar ou atualizar

1. Feche o jogo e faça uma cópia dos seus saves. Evite combinar o LongerDaysMod com outro mod que altere a velocidade do relógio.
2. [Baixe o script](https://github.com/vss-vinicius/LongerDaysMod/raw/refs/tags/v1.2/LongerDaysMod.ts4script). Se preferir o ZIP, extraia dele apenas `LongerDaysMod.ts4script`. **Mantenha o próprio arquivo .ts4script compactado.**
3. Abra a pasta `Documentos\Electronic Arts\The Sims 4\Mods`. Se usava uma versão anterior, retire `Dia48_Vini.ts4script` e substitua qualquer cópia antiga de `LongerDaysMod.ts4script`. Deixe apenas uma versão instalada.
4. Coloque `LongerDaysMod.ts4script` diretamente na pasta `Mods`.
5. Em **Opções de Jogo → Outros**, habilite o conteúdo personalizado e as modificações de script. Aplique as alterações, feche o jogo e abra novamente.

## Como usar

Carregue uma família e jogue normalmente. A ativação é automática. 

**Se você usava a versão 1.0 ou 1.1**, o relógio pode mostrar outro dia ou horário na primeira carga. A 1.2 volta a interpretar as datas gravadas na unidade original do jogo. Confira a agenda e os eventos em andamento e use **Salvar como** para manter uma cópia do progresso anterior. O mod não edita os arquivos de partida.

Para conferir o funcionamento, pressione **Ctrl + Shift + C** durante uma partida e digite um dos comandos opcionais.

| Comando | Para que serve |
| :--- | :--- |
| `longerdaysmod.status` | Exibe a versão, o estado do mod, a duração calculada do dia e os contadores de ações, animações, imagem e áudio. |
| `longerdaysmod.medir` | Inicia uma medição. Deixe passar uma hora Sim em velocidade 1, sem pausar nem viajar. Repita o comando. O resultado esperado é de cerca de 120 segundos reais. |
| `longerdaysmod.animacoes` | Desliga ou religa a compensação de espera das próximas animações na sessão atual. Use se notar gestos cortados ou fora de sincronia. A agenda e a duração do dia continuam iguais. |

**Para conferir o som**, escolha um canal com áudio em velocidade 1, mantenha a câmera perto da TV e alterne entre 2, 3 e 1. Depois pause, retome e troque de canal. O contador `Audio ajustado` registra as listas de vídeo em que o mod removeu o silenciamento. Pode ficar em zero quando o aparelho já mantinha o áudio ao acelerar.

**Para desinstalar**, feche o jogo, retire o arquivo da pasta `Mods` e abra o jogo novamente. Confira o horário e a agenda antes de salvar.

## Compatibilidade e suporte

A versão 1.2 passou por 21.039 verificações fora do jogo com arquivos da versão **1.130.60.1030 para PC**. Essas verificações incluem simulações e repetições. Elas não cobrem todas as expansões, combinações de mods ou a reprodução real do som e da imagem no jogo.

[Detalhes dos testes](Fonte/VALIDACAO.txt) · [Código do mod](Fonte/longerdaysmod.py) · [Testes de ações](Fonte/test37.py) · [Testes de agenda](Fonte/calendar37.py)

Se encontrar um problema, [abra uma issue](https://github.com/vss-vinicius/LongerDaysMod/issues/new) com a versão do jogo, o resultado de `longerdaysmod.status` e os passos para reproduzir o erro.

<details>
<summary>Verificar os arquivos por SHA-256</summary>

| Arquivo | SHA-256 |
| --- | --- |
| `LongerDaysMod.ts4script` | `88ea353278b82fa8a4e9f0ec3169f7f140067d787f45aafbae7261df35cf23d2` |
| `LongerDaysMod_v1.2.zip` | `a14287188b8be2668dc261b1f5399bd7f426bfb21ecf241067c099aa2f042a59` |

</details>

---

Mod independente de [@vss-vinicius](https://github.com/vss-vinicius) para *The Sims 4*. Sem vínculo oficial com a Electronic Arts ou a Maxis.
