# GitDesk

Uma interface gráfica simples para os comandos do Git que você usa no dia a dia.
A ideia é não precisar decorar `add`, `commit`, `push` e afins: você escolhe a
pasta, marca os arquivos e clica.

Feito com Python e Tkinter, sem dependências externas.

## O que dá pra fazer

- Escolher a pasta do projeto ou clonar um repositório a partir do link
- Configurar o remoto (`origin`)
- Iniciar um repositório (`git init`)
- Ver os arquivos alterados com a situação de cada um (novo, modificado, removido...)
- Marcar arquivos específicos ou adicionar tudo de uma vez
- Criar e trocar de branch
- Fazer commit, push e pull
- Ver o histórico recente

Cada comando executado aparece na área de saída, então dá pra ir aprendendo o
Git enquanto usa.

## Requisitos

- [Git](https://git-scm.com) instalado e no PATH
- Python 3.8 ou superior com Tkinter

O Tkinter já vem junto no instalador oficial do Python no Windows e no macOS.
No Linux, instale com o gerenciador de pacotes da distribuição, por exemplo:

```
sudo apt install python3-tk
```

## Como rodar

```
start.bat
```

## Uso rápido

1. Clique em **Escolher** e selecione a pasta do projeto.
2. Se ainda não for um repositório, clique em **Inicializar (init)**.
3. Cole o link do repositório em **Remoto** e clique em **Salvar remoto**.
4. Marque os arquivos na lista (ou use **Adicionar tudo**).
5. Escreva a mensagem do commit e clique em **Commit** ou **Commit + Push**.

## Licença

MIT. Veja [LICENSE](LICENSE).
