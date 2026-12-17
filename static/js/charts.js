// Dashboard: gráfico de evolução (Chart.js) cruzado com as metas + filtros da linha do tempo.
(function () {
  const bruto = document.getElementById('dados-grafico');
  const dados = bruto ? JSON.parse(bruto.textContent) : { registros: [], metas: [] };
  const canvas = document.getElementById('grafico-evolucao');
  const vazio = document.getElementById('grafico-vazio');
  let grafico = null;

  function desenhar(periodo) {
    if (!canvas) return;
    if (typeof Chart === 'undefined') {
      vazio.textContent = 'Não foi possível carregar o Chart.js (verifique a conexão).';
      vazio.hidden = false;
      return;
    }
    const registros = dados.registros.filter((r) => periodo === 'todos' || r.periodicidade === periodo);
    vazio.hidden = registros.length > 0;
    vazio.textContent = 'Nenhuma medição para este filtro.';
    const rotulos = registros.map((r) => r.data);

    const series = [
      { label: 'Peso (kg)', data: registros.map((r) => r.peso), borderColor: '#5145b7', backgroundColor: '#5145b7', yAxisID: 'y', tension: 0.3 },
      { label: '% Gordura', data: registros.map((r) => r.gordura), borderColor: '#16849b', backgroundColor: '#16849b', yAxisID: 'y1', tension: 0.3 },
    ];
    // Uma linha tracejada por meta ativa, no eixo da métrica correspondente.
    dados.metas.forEach((m) => {
      const peso = m.tipo === 'peso';
      series.push({
        label: 'Meta: ' + m.titulo, data: rotulos.map(() => m.valor_alvo),
        borderColor: peso ? '#a35e28' : '#b27e24', borderDash: [6, 6], pointRadius: 0,
        yAxisID: peso ? 'y' : 'y1', fill: false,
      });
    });

    if (grafico) grafico.destroy();
    grafico = new Chart(canvas, {
      type: 'line',
      data: { labels: rotulos, datasets: series },
      options: {
        responsive: true, maintainAspectRatio: false, interaction: { mode: 'index', intersect: false },
        scales: {
          y: { position: 'left', title: { display: true, text: 'Peso (kg)' } },
          y1: { position: 'right', title: { display: true, text: '% Gordura' }, grid: { drawOnChartArea: false } },
        },
      },
    });
  }

  const filtro = document.getElementById('filtro-periodo');
  if (filtro) {
    filtro.addEventListener('click', (e) => {
      const botao = e.target.closest('button[data-p]');
      if (!botao) return;
      filtro.querySelectorAll('button').forEach((b) => {
        b.classList.toggle('ativo', b === botao);
        b.setAttribute('aria-pressed', String(b === botao));
      });
      desenhar(botao.dataset.p);
    });
    desenhar('todos');
  }

  // Linha do tempo: busca, ordenação e filtro por periodicidade (no navegador).
  const lista = document.getElementById('timeline');
  if (lista) {
    const busca = document.getElementById('busca');
    const ordem = document.getElementById('ordem');
    const periodo = document.getElementById('filtro-tl');
    const aplicar = () => {
      const termo = busca.value.trim().toLowerCase();
      const itens = Array.from(lista.querySelectorAll('.item'));
      itens.sort((a, b) => (ordem.value === 'asc' ? 1 : -1) * a.dataset.ordem.localeCompare(b.dataset.ordem));
      itens.forEach((item) => {
        item.hidden = !(item.dataset.busca.includes(termo) && (periodo.value === 'todos' || item.dataset.p === periodo.value));
        lista.appendChild(item);
      });
    };
    [busca, ordem, periodo].forEach((c) => c.addEventListener('input', aplicar));
  }
})();
