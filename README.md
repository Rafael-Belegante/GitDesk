# GitDesk

Uma janela para rodar os comandos do Git que aparecem todo dia sem ter que
decorar cada um. Você escolhe a pasta, marca os arquivos e clica. Todo comando
executado fica visível na área de saída, então serve também pra ir pegando o
jeito do Git.

Escrito em Python com Tkinter, só com a biblioteca padrão.

## Recursos

- Escolher a pasta do projeto ou clonar a partir de um link
- Scripts `start.bat` (Windows) e `start.sh` (Linux/macOS) para abrir com duplo clique
- `git init` e configuração do remoto (`origin`)
- Lista de arquivos alterados mostrando a situação de cada um
- Adicionar arquivos específicos ou tudo de uma vez
- Criar e trocar de branch
- Commit, push, pull e histórico
- Configurar nome e e-mail globais e trocar quando quiser
- Salvar o token do GitHub para não digitar senha a cada push
- Gerar `.gitignore` a partir de presets (Python, Java, Android, Node, C/C++ e sistema/editores)

## Requisitos

- [Git](https://git-scm.com)
- Python 3.8 ou superior com Tkinter

No Windows e no macOS o Tkinter já vem no instalador do python.org. No Linux,
instale pelo gerenciador da distribuição:

```
sudo apt install python3-tk
```

## Rodando

```
python gitdesk.py
```

No Windows dá para usar o `start.bat` e no Linux/macOS o `start.sh` (`./start.sh`)
para abrir sem digitar o comando.

## Primeiros passos

1. **Escolher** e selecione a pasta do projeto.
2. Se ainda não for um repositório, clique em **Inicializar (init)**.
3. Cole o link do repositório no campo **Remoto** e clique em **Salvar remoto**.
4. Marque os arquivos na lista ou use **+ Tudo**.
5. Escreva a mensagem e clique em **Commit** ou **Commit + Push**.

## Bom saber

- **Clonar** cria uma subpasta com o nome do repositório dentro da pasta escolhida
  e já abre o projeto clonado.
- Se você escolher uma subpasta de um repositório, o GitDesk passa a trabalhar a
  partir da raiz dele.
- Push, pull e clone rodam em segundo plano, um de cada vez; os outros botões
  pedem para aguardar até terminar.
- O Git nunca pede usuário e senha no terminal pelo GitDesk. Se o remoto exigir
  login, salve o token em **Configurações** (no Windows o Git Credential Manager
  também pode abrir a própria janela de login).
- **Pull** num repositório criado com `init` puxa de `origin/<branch atual>`; se
  você nunca escolheu entre merge e rebase, usa merge.

## Testes

```
python -m unittest -v test_gitdesk
```

Os testes criam repositórios temporários e não alteram a configuração global
do Git.

## Identidade e token

Em **Configurações** você define o nome e o e-mail que assinam os commits e pode
guardar um token do GitHub. Gere o token em `github.com/settings/tokens` com o
escopo `repo` e cole no campo Token. O Git passa a lembrar da credencial e não
pede mais senha nos envios.

## Licença

MIT. Veja [LICENSE](LICENSE).
