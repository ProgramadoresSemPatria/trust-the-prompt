"use client";

import { useState } from "react";
import { mockProfile } from "./mock-profile";

const radarCenter = { x: 190, y: 155 };
const radarRadius = 112;

function radarPoint(index: number, total: number, radius: number) {
  const angle = -Math.PI / 2 + (2 * Math.PI * index) / total;
  return `${radarCenter.x + Math.cos(angle) * radius},${radarCenter.y + Math.sin(angle) * radius}`;
}

function SkillsRadar() {
  const skills = mockProfile.assessment.skills;
  const values = skills.map((skill, index) => {
    const angle = -Math.PI / 2 + (2 * Math.PI * index) / skills.length;
    const radius = (skill.score / 100) * radarRadius;
    return `${radarCenter.x + Math.cos(angle) * radius},${radarCenter.y + Math.sin(angle) * radius}`;
  });

  return (
    <div className="profile-radar-wrap">
      <svg className="profile-radar" viewBox="0 0 380 310" role="img" aria-labelledby="radar-title radar-description">
        <title id="radar-title">Mapa de competências</title>
        <desc id="radar-description">Gráfico radar com sete competências avaliadas entre zero e cem.</desc>
        {[0.25, 0.5, 0.75, 1].map((scale) => (
          <polygon
            key={scale}
            points={skills.map((_, index) => radarPoint(index, skills.length, radarRadius * scale)).join(" ")}
            className="profile-radar-grid"
          />
        ))}
        {skills.map((skill, index) => (
          <line
            key={skill.name}
            x1={radarCenter.x}
            y1={radarCenter.y}
            x2={radarPoint(index, skills.length, radarRadius).split(",")[0]}
            y2={radarPoint(index, skills.length, radarRadius).split(",")[1]}
            className="profile-radar-axis"
          />
        ))}
        <polygon points={values.join(" ")} className="profile-radar-area" />
        {skills.map((skill, index) => {
          const angle = -Math.PI / 2 + (2 * Math.PI * index) / skills.length;
          const labelRadius = radarRadius + 30;
          const x = radarCenter.x + Math.cos(angle) * labelRadius;
          const y = radarCenter.y + Math.sin(angle) * labelRadius;
          return (
            <text key={skill.name} x={x} y={y} textAnchor={x < radarCenter.x - 8 ? "end" : x > radarCenter.x + 8 ? "start" : "middle"} className="profile-radar-label">
              {skill.name}
            </text>
          );
        })}
      </svg>
      <ul className="profile-skill-list">
        {skills.map((skill) => (
          <li key={skill.name}><span>{skill.name}</span><strong>{skill.score}</strong></li>
        ))}
      </ul>
    </div>
  );
}

export function ProfilePage() {
  const [privacy, setPrivacy] = useState(() => Object.fromEntries(mockProfile.privacy.map((item) => [item.id, item.enabled])));
  const [activePreview, setActivePreview] = useState("Em andamento");
  const [copied, setCopied] = useState(false);
  const [editingName, setEditingName] = useState(false);
  const [displayName, setDisplayName] = useState(mockProfile.name);
  const assessment = mockProfile.assessment;

  async function copyCertificateLink() {
    try {
      await navigator.clipboard.writeText(`${window.location.origin}/certificado/${mockProfile.certificate.id}`);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2200);
    } catch {
      setCopied(false);
    }
  }

  return (
    <main className="profile-page">
      <header className="profile-header">
        <div className="profile-header-inner">
          <a className="profile-brand" href="/home"><img src="/images/brand/lantern.svg" alt="" />Trust the Prompt</a>
          <nav className="profile-nav" aria-label="Navegação do perfil">
            <a href="#perfil">Perfil</a><a href="#avaliacao">Avaliação</a><a href="#certificado">Certificado</a>
          </nav>
          <div className="profile-user"><span className="profile-user-avatar">MS</span><span>{mockProfile.name}</span><span aria-hidden="true">⌄</span></div>
        </div>
      </header>

      <div className="profile-shell">
        <section className="profile-intro" id="perfil">
          <div><p className="profile-kicker">Perfil da candidata</p><h1>Seu trabalho.<br />Evidenciado com<br />clareza.</h1></div>
          <p className="profile-intro-copy">Uma visão completa da sua experiência, avaliação e certificado — sem expor dados sensíveis.</p>
        </section>

        <div className="profile-preview" aria-label="Prévia dos estados de perfil">
          <span className="profile-micro">Prévia dos estados</span>
          <div className="profile-preview-options">
            {["Em andamento", "Perfil vazio", "Sem avaliação", "Problema no certificado"].map((state) => (
              <button type="button" key={state} className={activePreview === state ? "is-active" : ""} aria-pressed={activePreview === state} onClick={() => setActivePreview(state)}>{state}</button>
            ))}
          </div>
        </div>

        <article className="profile-identity">
          <div className="profile-avatar">MS</div>
          <div className="profile-identity-info">
            <div className="profile-name-line">{editingName ? <input className="profile-name-input" aria-label="Seu nome" value={displayName} onChange={(event) => setDisplayName(event.target.value)} autoFocus /> : <h2>{displayName}</h2>}<span className="profile-tag">{mockProfile.role}</span></div>
            <p>{mockProfile.email}</p>
            <a className="profile-github" href="https://github.com" target="_blank" rel="noreferrer"><span aria-hidden="true">◎</span>{mockProfile.github} <span aria-hidden="true">↗</span></a>
          </div>
          <button className="profile-button profile-button-dark" type="button" onClick={() => setEditingName((editing) => !editing)}>{editingName ? "Salvar nome" : "Editar perfil"} <span aria-hidden="true">→</span></button>
        </article>

        <section className="profile-section" aria-labelledby="profile-summary-title">
          <div className="profile-section-head"><div><p className="profile-kicker">01 / Perfil extraído</p><h2 id="profile-summary-title">O que entendemos.</h2></div><p>Uma leitura concisa da sua trajetória profissional.</p></div>
          <article className="profile-paper profile-summary">
            <div className="profile-summary-top">
              <div><p className="profile-micro">Nível estimado</p><h3>{mockProfile.experience}</h3><p className="profile-muted">{mockProfile.experienceRange}</p></div>
              <div><p className="profile-micro">Stacks detectadas</p><div className="profile-pills">{mockProfile.stacks.map((stack) => <span key={stack}>{stack}</span>)}</div></div>
            </div>
            <div className="profile-summary-bottom">
              <div><p className="profile-micro">Principais projetos</p><ol className="profile-projects">{mockProfile.projects.map((project, index) => <li key={project.name}><span>{String(index + 1).padStart(2, "0")}</span><div><strong>{project.name}</strong><small>{project.detail}</small></div></li>)}</ol></div>
              <div><p className="profile-micro">Pontos de melhoria</p><p className="profile-improvement">Precisamos de mais evidências sobre estratégia de observabilidade e migrações de dados em larga escala.</p></div>
            </div>
            <footer className="profile-summary-footer"><span aria-hidden="true">✦</span>Gerado por IA a partir dos seus documentos</footer>
          </article>
        </section>

        <section className="profile-section" id="avaliacao" aria-labelledby="profile-assessment-title">
          <div className="profile-section-head"><div><p className="profile-kicker">02 / Avaliação</p><h2 id="profile-assessment-title">Avaliação em andamento.</h2></div><p>Seu progresso é salvo após cada desafio.</p></div>
          <article className="profile-assessment-card">
            <div className="profile-assessment-top"><div><p className="profile-micro">Trilha escolhida</p><h3>{assessment.track}</h3></div><span className="profile-tag-green">{activePreview}</span></div>
            <div className="profile-progress-copy"><strong>Desafio {assessment.completed} de {assessment.total}</strong><strong>{assessment.percent}%</strong></div>
            <div className="profile-progress"><span style={{ width: `${assessment.percent}%` }} /></div>
            <p className="profile-muted">Seu trabalho está salvo. Continue quando estiver pronta.</p>
            <div className="profile-assessment-meta"><div><span>Início</span><strong>{assessment.startedAt}</strong></div><div><span>Previsão de término</span><strong>{assessment.expectedAt}</strong></div><div><span>Nota final</span><strong>Pendente</strong></div><div><span>Confiança</span><strong>Calculada ao concluir</strong></div></div>
          </article>
        </section>

        <section className="profile-section" aria-labelledby="profile-skills-title">
          <div className="profile-section-head"><div><p className="profile-kicker">03 / Competências</p><h2 id="profile-skills-title">Como você trabalha com IA.</h2></div><p>Medido a partir de decisões e raciocínio — não de truques de prompt.</p></div>
          <div className="profile-skills-panel"><article className="profile-radar-card"><p className="profile-micro">Seu mapa de competências</p><h3>{assessment.track}</h3><p className="profile-score">84<span>/100 · visão geral</span></p><SkillsRadar /><p className="profile-micro">Resultado da avaliação · 7 competências</p></article><div className="profile-strengths">{mockProfile.strengths.map((item) => <article key={item.title}><p className="profile-micro">{item.label}</p><h3>{item.title}</h3><p>{item.text}</p></article>)}</div></div>
        </section>

        <section className="profile-section" id="certificado" aria-labelledby="profile-certificate-title">
          <div className="profile-section-head"><div><p className="profile-kicker">04 / Certificado</p><h2 id="profile-certificate-title">Uma prova que acompanha você.</h2></div><p>Verificável publicamente, apenas com os dados que você escolher compartilhar.</p></div>
          <article className="profile-certificate-wrap"><div className="profile-certificate"><div className="profile-cert-heading"><span className="profile-cert-icon"><img src="/images/brand/lantern.svg" alt="" /></span><div><p className="profile-micro">Certificado Trust the Prompt</p><h3>{mockProfile.certificate.track}</h3></div></div><div className="profile-cert-status"><span className="profile-tag-green">Válido</span><span>Válido, recente</span></div><p className="profile-cert-description">{displayName.split(" ")[0]} demonstrou julgamento confiável ao direcionar, verificar e aprimorar trabalhos realizados com o apoio de IA.</p><div className="profile-cert-meta"><div><span>Emitido em</span><strong>{mockProfile.certificate.issuedAt}</strong></div><div><span>Válido até</span><strong>{mockProfile.certificate.validUntil}</strong></div><div><span>ID do certificado</span><strong>{mockProfile.certificate.id}</strong></div></div><div className="profile-cert-actions"><button className="profile-button profile-button-dark" type="button" onClick={copyCertificateLink}>{copied ? "Link copiado" : "Copiar link de verificação"}</button><button className="profile-button profile-button-outline" type="button" onClick={() => window.print()}>Baixar PDF <span aria-hidden="true">↓</span></button></div></div><div className="profile-qr" aria-label="Código ilustrativo do certificado"><div className="profile-qr-pattern" aria-hidden="true">{Array.from({ length: 169 }, (_, index) => {
            const row = Math.floor(index / 13);
            const column = index % 13;
            const inFinder = (row < 5 && column < 5) || (row < 5 && column > 7) || (row > 7 && column < 5);
            const localRow = row < 5 ? row : row > 7 ? row - 8 : row;
            const localColumn = column < 5 ? column : column > 7 ? column - 8 : column;
            const finderPixel = localRow === 0 || localRow === 4 || localColumn === 0 || localColumn === 4 || (localRow === 2 && localColumn === 2);
            const filled = inFinder ? finderPixel : (row * 7 + column * 11 + row * column) % 5 < 2;
            return <i key={index} className={filled ? "is-filled" : ""} />;
          })}</div><span>Escaneie para verificar</span></div></article>
        </section>

        <section className="profile-section profile-privacy-section" aria-labelledby="profile-privacy-title">
          <div className="profile-section-head"><div><p className="profile-kicker">05 / Privacidade</p><h2 id="profile-privacy-title">Seus dados, sua decisão.</h2></div><p>Altere como seu perfil e certificado podem ser usados.</p></div>
          <article className="profile-privacy-card"><div className="profile-privacy-options">{mockProfile.privacy.map((item) => <div className="profile-privacy-row" key={item.id}><div><strong>{item.title}</strong><p>{item.description}</p></div><button type="button" role="switch" aria-checked={Boolean(privacy[item.id])} aria-label={item.title} className={`profile-switch${privacy[item.id] ? " is-on" : ""}`} onClick={() => setPrivacy((current) => ({ ...current, [item.id]: !current[item.id] }))}><span /></button></div>)}</div><footer className="profile-privacy-footer"><div><span className="profile-micro">Versão dos termos</span><strong>v2.4 · aceita em 18 mai. 2025</strong></div><div className="profile-privacy-links"><button type="button">Solicitar exclusão dos dados <span aria-hidden="true">→</span></button><button type="button">Contestar resultado / solicitar revisão humana <span aria-hidden="true">→</span></button></div></footer></article>
        </section>
      </div>

      <footer className="profile-footer"><a className="profile-brand" href="/home"><img src="/images/brand/lantern.svg" alt="" />Trust the Prompt</a><a href="#profile-privacy-title">Privacidade</a></footer>
    </main>
  );
}
