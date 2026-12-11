export default function Hero() {
  return (<section className="hero">
    <div className="hero-copy">
      <div className="eyebrow">Turismo en Bogotá · Prototipo</div>
      <h1>Bogotá merece<br />
        <span>un plan a tu medida.</span>
      </h1>
      <p>Cuéntanos qué te gusta, cuánto tiempo y presupuesto tienes. Mapa Rolo organiza tus intereses y propone un plan por la ciudad.</p>
      <div className="hero-tags">
        <span>Intereses y presupuesto</span>
        <span>Plan con fuentes</span>
        <span>Revisión humana</span>
      </div>
    </div>
    <aside className="flow-card" aria-label="Cómo funciona Mapa Rolo">
      <h2>Así funciona</h2>
      <ol className="flow-list">
        <li>
          <span className="flow-step">1</span>
          <div><b>Describe</b><p>Cuéntanos intereses, tiempo, presupuesto y zona.</p></div>
        </li>
        <li>
          <span className="flow-step">2</span>
          <div><b>Analiza</b><p>Mapa Rolo consulta fuentes y clima de Bogotá.</p></div>
        </li>
        <li>
          <span className="flow-step">3</span>
          <div><b>Planifica</b><p>Recibe lugares sugeridos y guarda tu itinerario.</p></div>
        </li>
      </ol>
    </aside>
  </section>);
}
