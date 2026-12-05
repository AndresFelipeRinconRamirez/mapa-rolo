export default function Hero() {
  return (<>
    <section className="hero">
      <div>
        <div className="eyebrow">PLATAFORMA DE SOPORTE · PROTOTIPO</div>
        <h1>Los problemas merecen<br />
          <span>una respuesta clara.</span>
        </h1>
        <p>Describe una situación técnica. La aplicación organiza el reporte y propone un siguiente paso.</p>
        <div className="hero-tags">
          <span>✦ IA generativa</span>
          <span>Respuesta estructurada</span>
          <span>Revisión humana</span>
        </div>
      </div>
      <div className="hero-art">
        <div className="orbit orbit-a"/>
        <div className="orbit orbit-b"/>
        <div className="art-core">✳</div>
        <div className="art-chip chip-one">texto → análisis</div>
        <div className="art-chip chip-two">API local</div>
        <div className="art-spark">✦</div>
      </div>
    </section>
    <section className="stat-row">
      <div className="stat-card">
        <small>FLUJO ACTIVO</small>
        <b>01 <span>/ 04</span>
        </b>
        <label>Reporte → análisis</label>
      </div>
      <div className="stat-card">
        <small>CAPACIDAD DE HOY</small>
        <b>Texto <span>+ Gemini</span>
        </b>
        <label>Reportes en memoria</label>
      </div>
      <div className="stat-card future-stat">
        <small>EN LAS SIGUIENTES ETAPAS</small>
        <b>Contexto <span>· memoria · acciones</span>
        </b>
        <label>Se habilitarán en la siguiente sesión</label>
      </div>
    </section>
    </>
  );
}
