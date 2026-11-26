import os
import re
import psycopg2
from psycopg2.extras import RealDictCursor
from nicegui import app, ui

app.add_static_files('/static', '.')

PORT = int(os.getenv('PORT', '8080'))

DATABASE_URL = os.getenv(
    'DATABASE_URL',
    'postgresql://neondb_owner:npg_0hKgv8FNPuoC@ep-bold-frog-bc570g4q-pooler.c-16.us-east-1.aws.neon.tech/neondb?sslmode=require'
)


def get_db_connection():
    return psycopg2.connect(DATABASE_URL, cursor_factory=RealDictCursor)


def inicializar_banco():
    try:
        conn = get_db_connection()
        cur = conn.cursor()

        cur.execute("""
            CREATE TABLE IF NOT EXISTS notas_fiscais_contratos (
                id SERIAL PRIMARY KEY,
                ano_contrato VARCHAR(4) NOT NULL,
                nome_contrato VARCHAR(255) NOT NULL,
                numero_nota VARCHAR(100) NOT NULL DEFAULT '',
                periodo_mes VARCHAR(60) NOT NULL,
                valor_nota NUMERIC(15, 2) DEFAULT 0.00,
                processo_sei VARCHAR(100) NOT NULL,
                numero_empenho VARCHAR(100) NOT NULL,
                autorizacao_fornecimento VARCHAR(100) NOT NULL,
                link_certidoes TEXT NOT NULL DEFAULT '',
                criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        cur.execute("""
            ALTER TABLE notas_fiscais_contratos
            ADD COLUMN IF NOT EXISTS numero_nota VARCHAR(100) NOT NULL DEFAULT '';
        """)
        cur.execute("""
            ALTER TABLE notas_fiscais_contratos
            ADD COLUMN IF NOT EXISTS link_certidoes TEXT NOT NULL DEFAULT '';
        """)

        conn.commit()
        cur.close()
        conn.close()
    except Exception as e:
        print(f'Erro ao inicializar o banco de dados: {e}')


def moeda_para_float(texto):
    if isinstance(texto, (int, float)):
        return float(texto)
    digitos = re.sub(r'\D', '', str(texto or ''))
    if not digitos:
        return 0.0
    return int(digitos) / 100.0


def float_para_moeda(valor_float):
    val = float(valor_float or 0.0)
    return f'R$ {val:,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')


def formatar_moeda_calculadora(valor_str):
    return float_para_moeda(moeda_para_float(valor_str))


inicializar_banco()


@ui.page('/')
def notas_fiscais_page():
    ui.colors(primary='#1e3a8a')

    # Cabeçalho
    with ui.header().classes('bg-blue-950 text-white p-4 flex justify-between items-center shadow-lg'):
        with ui.row().classes('items-center gap-3'):
            ui.icon('receipt_long', size='32px').classes('text-blue-300')
            ui.label('Procuradoria do Município').classes('text-2xl font-bold tracking-wide')

        ui.button(
            'Voltar ao Portal',
            on_click=lambda: ui.open('https://portal-sistemas-procuradoria.onrender.com')
        ).classes('bg-blue-800 text-white text-sm')

    with ui.column().classes('w-full p-6 max-w-7xl mx-auto items-center'):

        # Título + Filtro por Ano do Contrato
        with ui.column().classes('text-center my-2 w-full items-center'):
            ui.label('Controle de Notas Fiscais por Contrato').classes('text-3xl font-extrabold text-gray-800 mb-1')

            with ui.row().classes('items-center gap-4 my-2 flex-wrap justify-center'):
                ui.label('Ano do Contrato:').classes('text-base font-bold text-gray-700')
                select_ano = ui.select(
                    options=['2023', '2024', '2025', '2026', '2027'],
                    value='2026',
                    on_change=lambda _: recarregar_tudo()
                ).classes('w-32').props('outlined dense bg-color=white')

                filtro_contrato = ui.select(
                    options=['Todos os Contratos'],
                    value='Todos os Contratos',
                    label='Filtrar Contrato',
                    on_change=lambda _: renderizar_contratos()
                ).classes('w-72').props('outlined dense bg-color=white')

        # Formulário de Lançamento de Nota Fiscal
        with ui.card().classes('w-full p-6 shadow-md rounded-xl border border-gray-200 bg-white my-4'):
            ui.label('Lançar Nova Nota Fiscal').classes('text-lg font-bold text-gray-800 mb-2')

            with ui.column().classes('w-full gap-4'):
                with ui.row().classes('w-full gap-4 flex-col sm:flex-row'):
                    nome_contrato = ui.input(
                        label='Nome do Contrato:',
                        placeholder='Ex: Contrato 012/2026 - Limpeza Urbana'
                    ).classes('w-full sm:w-5/12').props('outlined dense')

                    numero_nota = ui.input(
                        label='Nº da Nota Fiscal:',
                        placeholder='Ex: NF 000123'
                    ).classes('w-full sm:w-2/12').props('outlined dense')

                    periodo_mes = ui.input(
                        label='Período do Serviço / Mês:',
                        placeholder='Ex: 11/2026 ou Novembro/2026'
                    ).classes('w-full sm:w-3/12').props('outlined dense')

                    valor_nota = ui.input(
                        label='Valor da Nota:',
                        value='R$ 0,00'
                    ).classes('w-full sm:w-2/12').props('outlined dense')

                with ui.row().classes('w-full gap-4 flex-col sm:flex-row'):
                    processo_sei = ui.input(
                        label='Nº Processo SEI:',
                        placeholder='Ex: 6010.2026/0001234-5'
                    ).classes('w-full sm:w-3/12').props('outlined dense')

                    numero_empenho = ui.input(
                        label='Nº do Empenho:',
                        placeholder='Ex: 2026NE000456'
                    ).classes('w-full sm:w-3/12').props('outlined dense')

                    autorizacao_fornecimento = ui.input(
                        label='Autorização de Fornecimento (AF):',
                        placeholder='Ex: AF 789/2026'
                    ).classes('w-full sm:w-3/12').props('outlined dense')

                    link_certidoes = ui.input(
                        label='Link Certidões Negativas:',
                        placeholder='https://...'
                    ).classes('w-full sm:w-3/12').props('outlined dense')

                valor_nota.on(
                    'update:model-value',
                    lambda e: setattr(valor_nota, 'value', formatar_moeda_calculadora(e.args))
                )

                def salvar_nota():
                    ano = select_ano.value
                    if (
                        not nome_contrato.value.strip()
                        or not numero_nota.value.strip()
                        or not periodo_mes.value.strip()
                        or not processo_sei.value.strip()
                        or not numero_empenho.value.strip()
                        or not autorizacao_fornecimento.value.strip()
                    ):
                        ui.notify('Preencha os campos obrigatórios da nota fiscal!', type='warning')
                        return

                    val_float = moeda_para_float(valor_nota.value)
                    if val_float <= 0:
                        ui.notify('Informe um valor da nota maior que R$ 0,00!', type='warning')
                        return

                    try:
                        conn = get_db_connection()
                        cur = conn.cursor()
                        cur.execute("""
                            INSERT INTO notas_fiscais_contratos
                            (ano_contrato, nome_contrato, numero_nota, periodo_mes, valor_nota,
                             processo_sei, numero_empenho, autorizacao_fornecimento, link_certidoes)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
                        """, (
                            ano,
                            nome_contrato.value.strip(),
                            numero_nota.value.strip(),
                            periodo_mes.value.strip(),
                            val_float,
                            processo_sei.value.strip(),
                            numero_empenho.value.strip(),
                            autorizacao_fornecimento.value.strip(),
                            link_certidoes.value.strip()
                        ))
                        conn.commit()
                        cur.close()
                        conn.close()

                        numero_nota.value = ''
                        periodo_mes.value = ''
                        valor_nota.value = 'R$ 0,00'
                        processo_sei.value = ''
                        numero_empenho.value = ''
                        autorizacao_fornecimento.value = ''
                        link_certidoes.value = ''

                        recarregar_tudo()
                        ui.notify(f'Nota lançada no contrato ({ano}) e soma atualizada!', type='positive')
                    except Exception as err:
                        ui.notify(f'Erro ao salvar nota fiscal: {err}', type='negative')

                with ui.row().classes('w-full justify-end mt-2'):
                    ui.button(
                        'Salvar Nota Fiscal',
                        icon='add',
                        on_click=salvar_nota
                    ).classes('bg-blue-900 text-white font-bold py-2 px-6 rounded-lg shadow-md')

        # Resumo geral do ano selecionado
        resumo_ano_label = ui.label('Total Geral do Ano: R$ 0,00').classes(
            'text-lg font-extrabold text-blue-950 self-end my-2'
        )

        # Container separado por contrato
        container_contratos = ui.column().classes('w-full gap-6 mt-2')

        # Modal de edição / exclusão de nota fiscal
        with ui.dialog() as modal_edicao, ui.card().classes('w-full max-w-lg p-6'):
            ui.label('Editar / Excluir Nota Fiscal').classes('text-xl font-bold mb-4 text-gray-800')

            edit_id = ui.input('ID').classes('hidden')
            edit_contrato = ui.input('Nome do Contrato').classes('w-full').props('outlined dense')
            edit_numero_nota = ui.input('Nº da Nota Fiscal').classes('w-full').props('outlined dense')
            edit_periodo = ui.input('Período do Serviço / Mês').classes('w-full').props('outlined dense')
            edit_valor = ui.input('Valor da Nota').classes('w-full').props('outlined dense')
            edit_sei = ui.input('Nº Processo SEI').classes('w-full').props('outlined dense')
            edit_empenho = ui.input('Nº do Empenho').classes('w-full').props('outlined dense')
            edit_af = ui.input('Autorização de Fornecimento (AF)').classes('w-full').props('outlined dense')
            edit_certidoes = ui.input('Link Certidões Negativas').classes('w-full').props('outlined dense')

            edit_valor.on(
                'update:model-value',
                lambda e: setattr(edit_valor, 'value', formatar_moeda_calculadora(e.args))
            )

            def salvar_edicao():
                try:
                    conn = get_db_connection()
                    cur = conn.cursor()
                    cur.execute("""
                        UPDATE notas_fiscais_contratos
                        SET nome_contrato = %s,
                            numero_nota = %s,
                            periodo_mes = %s,
                            valor_nota = %s,
                            processo_sei = %s,
                            numero_empenho = %s,
                            autorizacao_fornecimento = %s,
                            link_certidoes = %s
                        WHERE id = %s;
                    """, (
                        edit_contrato.value.strip(),
                        edit_numero_nota.value.strip(),
                        edit_periodo.value.strip(),
                        moeda_para_float(edit_valor.value),
                        edit_sei.value.strip(),
                        edit_empenho.value.strip(),
                        edit_af.value.strip(),
                        edit_certidoes.value.strip(),
                        int(edit_id.value)
                    ))
                    conn.commit()
                    cur.close()
                    conn.close()

                    modal_edicao.close()
                    recarregar_tudo()
                    ui.notify('Nota fiscal atualizada!', type='positive')
                except Exception as err:
                    ui.notify(f'Erro ao atualizar nota: {err}', type='negative')

            def excluir_nota():
                try:
                    conn = get_db_connection()
                    cur = conn.cursor()
                    cur.execute('DELETE FROM notas_fiscais_contratos WHERE id = %s;', (int(edit_id.value),))
                    conn.commit()
                    cur.close()
                    conn.close()

                    modal_edicao.close()
                    recarregar_tudo()
                    ui.notify('Nota fiscal excluída!', type='negative')
                except Exception as err:
                    ui.notify(f'Erro ao excluir nota: {err}', type='negative')

            with ui.row().classes('w-full justify-between mt-4'):
                ui.button('Excluir', color='red', on_click=excluir_nota).classes('text-white')
                with ui.row().classes('gap-2'):
                    ui.button('Cancelar', on_click=modal_edicao.close).props('flat')
                    ui.button('Salvar Alterações', color='primary', on_click=salvar_edicao)

        def abrir_edicao(nota):
            edit_id.value = str(nota['id'])
            edit_contrato.value = nota['nome_contrato']
            edit_numero_nota.value = nota.get('numero_nota', '')
            edit_periodo.value = nota['periodo_mes']
            edit_valor.value = float_para_moeda(nota['valor_nota'])
            edit_sei.value = nota['processo_sei']
            edit_empenho.value = nota['numero_empenho']
            edit_af.value = nota['autorizacao_fornecimento']
            edit_certidoes.value = nota.get('link_certidoes', '')
            modal_edicao.open()

        dados_ano_cache = []

        def recarregar_tudo():
            nonlocal dados_ano_cache
            ano = select_ano.value
            try:
                conn = get_db_connection()
                cur = conn.cursor()
                cur.execute("""
                    SELECT id, ano_contrato, nome_contrato, numero_nota, periodo_mes, valor_nota,
                           processo_sei, numero_empenho, autorizacao_fornecimento, link_certidoes
                    FROM notas_fiscais_contratos
                    WHERE ano_contrato = %s
                    ORDER BY nome_contrato ASC, id ASC;
                """, (ano,))
                dados_ano_cache = cur.fetchall()
                cur.close()
                conn.close()
            except Exception as err:
                ui.notify(f'Erro ao buscar notas: {err}', type='negative')
                dados_ano_cache = []

            contratos_unicos = sorted({r['nome_contrato'] for r in dados_ano_cache})
            opcoes_filtro = ['Todos os Contratos'] + contratos_unicos
            filtro_contrato.options = opcoes_filtro
            if filtro_contrato.value not in opcoes_filtro:
                filtro_contrato.value = 'Todos os Contratos'
            filtro_contrato.update()

            renderizar_contratos()

        def renderizar_contratos():
            container_contratos.clear()
            ano = select_ano.value
            contrato_escolhido = filtro_contrato.value

            grupos: dict[str, list[dict]] = {}
            for r in dados_ano_cache:
                nome_c = r['nome_contrato']
                if contrato_escolhido != 'Todos os Contratos' and nome_c != contrato_escolhido:
                    continue
                grupos.setdefault(nome_c, []).append(r)

            total_geral_ano = sum(float(r['valor_nota'] or 0.0) for r in dados_ano_cache)
            resumo_ano_label.text = f'Total Geral do Ano ({ano}): {float_para_moeda(total_geral_ano)}'

            if not grupos:
                with container_contratos:
                    with ui.card().classes('w-full p-6 text-center bg-white rounded-xl border border-gray-200'):
                        ui.label(f'Nenhuma nota fiscal lançada para o ano {ano}.').classes('text-gray-500')
                return

            colunas = [
                {'name': 'numero_nota', 'label': 'Nº Nota Fiscal', 'field': 'numero_nota', 'align': 'left', 'sortable': True},
                {'name': 'periodo_mes', 'label': 'Período / Mês', 'field': 'periodo_mes', 'align': 'left', 'sortable': True},
                {'name': 'processo_sei', 'label': 'Nº Processo SEI', 'field': 'processo_sei', 'align': 'left', 'sortable': True},
                {'name': 'numero_empenho', 'label': 'Nº Empenho', 'field': 'numero_empenho', 'align': 'left', 'sortable': True},
                {'name': 'autorizacao_fornecimento', 'label': 'Autorização de Fornecimento', 'field': 'autorizacao_fornecimento', 'align': 'left', 'sortable': True},
                {'name': 'link_certidoes', 'label': 'Certidões Negativas', 'field': 'link_certidoes', 'align': 'center'},
                {'name': 'valor_txt', 'label': 'Valor da Nota', 'field': 'valor_txt', 'align': 'right', 'sortable': True},
            ]

            with container_contratos:
                for nome_c, notas in grupos.items():
                    soma_contrato = sum(float(n['valor_nota'] or 0.0) for n in notas)
                    with ui.card().classes('w-full p-5 shadow-md rounded-xl border border-blue-100 bg-white'):
                        with ui.row().classes('w-full justify-between items-center mb-3 flex-wrap gap-2'):
                            with ui.column().classes('gap-0'):
                                ui.label(nome_c).classes('text-lg font-bold text-blue-950')
                                ui.label(
                                    f'{len(notas)} nota(s) lançada(s) • Exercício {ano} • Duplo clique para editar/excluir'
                                ).classes('text-xs text-gray-500')

                            ui.badge(
                                f'Soma do Contrato: {float_para_moeda(soma_contrato)}',
                                color='blue-900'
                            ).classes('text-sm font-bold px-3 py-1.5 text-white')

                        rows = [
                            {
                                'id': n['id'],
                                'nome_contrato': n['nome_contrato'],
                                'numero_nota': n.get('numero_nota') or '-',
                                'periodo_mes': n['periodo_mes'],
                                'processo_sei': n['processo_sei'],
                                'numero_empenho': n['numero_empenho'],
                                'autorizacao_fornecimento': n['autorizacao_fornecimento'],
                                'link_certidoes': n.get('link_certidoes') or '',
                                'valor_nota': float(n['valor_nota'] or 0.0),
                                'valor_txt': float_para_moeda(n['valor_nota']),
                            }
                            for n in notas
                        ]

                        tbl = ui.table(
                            columns=colunas,
                            rows=rows,
                            row_key='id'
                        ).classes('w-full border border-gray-100 cursor-pointer')
                        tbl.add_slot('body-cell-link_certidoes', '''
                            <q-td :props="props">
                                <a v-if="props.value" :href="props.value" target="_blank" class="text-blue-700 font-bold underline">Certidões ↗</a>
                                <span v-else class="text-gray-400">-</span>
                            </q-td>
                        ''')
                        tbl.on('row-dblclick', lambda e: abrir_edicao(e.args[1]))

        recarregar_tudo()

    with ui.footer().classes('bg-gray-100 text-gray-600 p-4 text-center text-sm border-t mt-12'):
        ui.label('Prefeitura Municipal de Francisco Morato — Procuradoria do Município © 2026')


if __name__ in {'__main__', '__mp_main__'}:
    ui.run(host='0.0.0.0', port=PORT, reload=False)
