import { useEffect, useState } from 'react';
import {
  Plus, RefreshCw, Pencil, Trash2, Eye, EyeOff,
  ChevronLeft, Tv, Layers3, Film, Save, X, ArrowLeft
} from 'lucide-react';

export default function SeriesModule({ API }) {
  const [series, setSeries] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [selected, setSelected] = useState(null);
  const [seasons, setSeasons] = useState([]);
  const [episodes, setEpisodes] = useState([]);
  const [selectedSeason, setSelectedSeason] = useState(null);

  const [seriesForm, setSeriesForm] = useState(null);
  const [seasonForm, setSeasonForm] = useState(null);
  const [episodeForm, setEpisodeForm] = useState(null);

  const [saving, setSaving] = useState(false);
  const [search, setSearch] = useState('');

  // Catálogo externo FlashTV
  const [providerSeries, setProviderSeries] = useState([]);
  const [providerLoading, setProviderLoading] = useState(false);
  const [providerError, setProviderError] = useState('');
  const [providerSearch, setProviderSearch] = useState('');
  const [providerPage, setProviderPage] = useState(1);
  const [importingSeriesId, setImportingSeriesId] = useState(null);
  const providerPerPage = 50;

  const request = async (url, options = {}) => {
    const response = await fetch(`${API}${url}`, {
      ...options,
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
        ...options.headers
      }
    });

    if (!response.ok) {
      const data = await response.json().catch(() => ({}));
      throw new Error(data.detail || `Error HTTP ${response.status}`);
    }

    if (response.status === 204) return null;
    return response.json();
  };

  const loadSeries = async () => {
    setLoading(true);
    setError('');
    try {
      const data = await request('/api/admin/series');
      setSeries(Array.isArray(data) ? data : data.series || []);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const loadProviderSeries = async () => {
    setProviderLoading(true);
    setProviderError('');
    try {
      const data = await request('/api/catalog/series');
      setProviderSeries(Array.isArray(data) ? data : Array.isArray(data?.series) ? data.series : Array.isArray(data?.data) ? data.data : []);
    } catch (e) {
      setProviderError(e.message || 'No se pudo cargar FlashTV.');
    } finally {
      setProviderLoading(false);
    }
  };

  const importProviderSeries = async (item) => {
    const providerId = item.series_id ?? item.id;
    if (!providerId || importingSeriesId !== null) return;

    setImportingSeriesId(String(providerId));
    try {
      await request('/api/admin/series/import/' + providerId, {
        method: 'POST'
      });
      alert(`"${item.name || item.title || "Serie"}" se importó correctamente a Alpha+.`);
      await loadSeries();
    } catch (e) {
      if (e.message.includes('ya fue importada')) {
        alert('Esta serie ya está en tu catálogo Alpha+.');
        await loadSeries();
      } else {
        alert(e.message);
      }
    } finally {
      setImportingSeriesId(null);
    }
  };

  const importedProviderIds = new Set(
    series
      .filter(item => item.provider_id)
      .map(item => String(item.provider_id))
  );

  const filteredProviderSeries = providerSeries.filter(item =>
    String(item.name || item.title || '')
      .toLowerCase()
      .includes(providerSearch.toLowerCase())
  );

  const providerTotalPages = Math.max(
    1,
    Math.ceil(filteredProviderSeries.length / providerPerPage)
  );

  const paginatedProviderSeries = filteredProviderSeries.slice(
    (providerPage - 1) * providerPerPage,
    providerPage * providerPerPage
  );

  const loadSeasons = async (seriesId) => {
    try {
      const data = await request(`/api/admin/series/${seriesId}/seasons`);
      setSeasons(Array.isArray(data) ? data : data.seasons || []);
    } catch (e) {
      setError(e.message);
    }
  };

  const loadEpisodes = async (seasonId) => {
    try {
      const data = await request(`/api/admin/seasons/${seasonId}/episodes`);
      setEpisodes(Array.isArray(data) ? data : data.episodes || []);
    } catch (e) {
      setError(e.message);
    }
  };

  useEffect(() => {
    loadSeries();
  }, []);

  const saveSeries = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError('');

    const payload = {
      title: seriesForm.title.trim(),
      description: String(seriesForm.description ?? '').trim() || null,
      poster_url: String(seriesForm.poster_url ?? '').trim() || null,
      year: seriesForm.year === '' ? null : Number(seriesForm.year),
      rating: seriesForm.rating === '' ? null : Number(seriesForm.rating),
      category_id: seriesForm.category_id === '' ? null : Number(seriesForm.category_id),

    };

    try {
      if (seriesForm.id) {
        await request(`/api/admin/series/${seriesForm.id}`, {
          method: 'PUT',
          body: JSON.stringify(payload)
        });
      } else {
        await request('/api/admin/series', {
          method: 'POST',
          body: JSON.stringify(payload)
        });
      }

      setSeriesForm(null);
      await loadSeries();
    } catch (e) {
      setError(e.message);
    } finally {
      setSaving(false);
    }
  };

  const toggleStatus = async (item) => {
    try {
      await request(`/api/admin/series/${item.id}/status`, {
        method: 'PATCH'
      });
      await loadSeries();
    } catch (e) {
      setError(e.message);
    }
  };

  const deleteSeries = async (item) => {
    if (!window.confirm(`¿Eliminar la serie "${item.title}"? Esta acción no se puede deshacer.`)) return;
    try {
      await request(`/api/admin/series/${item.id}`, { method: 'DELETE' });
      if (selected?.id === item.id) setSelected(null);
      await loadSeries();
    } catch (e) {
      setError(e.message);
    }
  };

  const openSeries = async (item) => {
    setSelected(item);
    setSelectedSeason(null);
    setEpisodes([]);
    setError('');
    await loadSeasons(item.id);
  };

  const saveSeason = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      const payload = {
        season_number: Number(seasonForm.season_number),
        title: seasonForm.title.trim() || null
      };

      if (seasonForm.id) {
        await request(`/api/admin/seasons/${seasonForm.id}`, {
          method: 'PUT',
          body: JSON.stringify(payload)
        });
      } else {
        await request(`/api/admin/series/${selected.id}/seasons`, {
          method: 'POST',
          body: JSON.stringify(payload)
        });
      }

      setSeasonForm(null);
      await loadSeasons(selected.id);
    } catch (e) {
      setError(e.message);
    } finally {
      setSaving(false);
    }
  };

  const deleteSeason = async (season) => {
    if (!window.confirm(`¿Eliminar ${season.title || `temporada ${season.season_number}`} y sus episodios?`)) return;
    try {
      await request(`/api/admin/seasons/${season.id}`, { method: 'DELETE' });
      if (selectedSeason?.id === season.id) {
        setSelectedSeason(null);
        setEpisodes([]);
      }
      await loadSeasons(selected.id);
    } catch (e) {
      setError(e.message);
    }
  };

  const openSeason = async (season) => {
    setSelectedSeason(season);
    await loadEpisodes(season.id);
  };

  const saveEpisode = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      const payload = {
        title: episodeForm.title.trim(),
        episode_number: Number(episodeForm.episode_number),
        description: episodeForm.description.trim() || null,
        duration: episodeForm.duration === '' ? null : Number(episodeForm.duration),
        source_url: episodeForm.source_url.trim() || null
      };

      if (episodeForm.id) {
        await request(`/api/admin/episodes/${episodeForm.id}`, {
          method: 'PUT',
          body: JSON.stringify(payload)
        });
      } else {
        await request(`/api/admin/seasons/${selectedSeason.id}/episodes`, {
          method: 'POST',
          body: JSON.stringify(payload)
        });
      }

      setEpisodeForm(null);
      await loadEpisodes(selectedSeason.id);
    } catch (e) {
      setError(e.message);
    } finally {
      setSaving(false);
    }
  };

  const deleteEpisode = async (episode) => {
    if (!window.confirm(`¿Eliminar el episodio "${episode.title}"?`)) return;
    try {
      await request(`/api/admin/episodes/${episode.id}`, { method: 'DELETE' });
      await loadEpisodes(selectedSeason.id);
    } catch (e) {
      setError(e.message);
    }
  };

  const visibleSeries = series.filter(item =>
    item.title.toLowerCase().includes(search.toLowerCase())
  );

  const field = (label, value, onChange, props = {}) => (
    <label className="sm-field">
      {label}
      <input value={value} onChange={e => onChange(e.target.value)} {...props} />
    </label>
  );

  return (
    <div className="series-module">
      <style>{`
        .series-module { color: #e5e7eb; }
        .sm-toolbar { display:flex; justify-content:space-between; align-items:center; gap:12px; flex-wrap:wrap; margin-bottom:20px; }
        .sm-toolbar h2 { margin:0 0 5px; }
        .sm-toolbar p { margin:0; color:#94a3b8; }
        .sm-actions { display:flex; gap:8px; flex-wrap:wrap; }
        .sm-btn { display:inline-flex; align-items:center; justify-content:center; gap:7px; border:1px solid #394354; border-radius:8px; padding:10px 13px; background:#202b3c; color:#e5e7eb; cursor:pointer; }
        .sm-btn.primary { background:#2563eb; border-color:#2563eb; color:white; }
        .sm-btn.danger { color:#fca5a5; }
        .sm-btn:disabled { opacity:.55; cursor:not-allowed; }
        .sm-search { width:100%; max-width:360px; padding:11px 13px; border-radius:8px; border:1px solid #394354; background:#111827; color:white; margin-bottom:18px; }
        .sm-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(210px,1fr)); gap:16px; }
        .sm-card { background:#171e2b; border:1px solid #303b4d; border-radius:12px; overflow:hidden; }
        .sm-poster { height:220px; background:#101827; display:flex; align-items:center; justify-content:center; overflow:hidden; }
        .sm-poster img { width:100%; height:100%; object-fit:cover; }
        .sm-body { padding:13px; }
        .sm-body h3 { margin:0 0 8px; font-size:16px; }
        .sm-muted { color:#94a3b8; font-size:13px; }
        .sm-status { display:inline-block; padding:4px 8px; border-radius:20px; font-size:11px; margin:8px 0 12px; }
        .sm-status.on { background:#123b2c; color:#4ade80; }
        .sm-status.off { background:#452525; color:#fca5a5; }
        .sm-empty { text-align:center; padding:45px 20px; border:1px dashed #394354; border-radius:12px; color:#aab3c5; }
        .sm-error { background:#451f27; color:#fecaca; padding:12px; border-radius:8px; margin-bottom:16px; }
        .sm-panel { background:#171e2b; border:1px solid #303b4d; border-radius:12px; padding:18px; margin-top:18px; }
        .sm-panel-head { display:flex; justify-content:space-between; align-items:center; gap:10px; flex-wrap:wrap; margin-bottom:15px; }
        .sm-panel-head h3 { margin:0; }
        .sm-list { display:grid; gap:10px; }
        .sm-row { display:flex; justify-content:space-between; align-items:center; gap:12px; flex-wrap:wrap; background:#111827; border:1px solid #303b4d; border-radius:9px; padding:12px; }
        .sm-row strong { display:block; margin-bottom:4px; }
        .sm-form { display:grid; grid-template-columns:1fr 1fr; gap:12px; margin:15px 0; padding:16px; background:#111827; border:1px solid #394354; border-radius:10px; }
        .sm-field { display:flex; flex-direction:column; gap:6px; color:#cbd5e1; font-size:13px; }
        .sm-field input, .sm-field textarea { width:100%; box-sizing:border-box; padding:10px; border:1px solid #394354; border-radius:7px; background:#171e2b; color:white; }
        .sm-field.full { grid-column:1/-1; }
        .sm-form-actions { grid-column:1/-1; display:flex; justify-content:flex-end; gap:8px; }
        @media(max-width:600px) { .sm-form { grid-template-columns:1fr; } .sm-field.full,.sm-form-actions { grid-column:auto; } }
      `}</style>

      {error && <div className="sm-error">{error}</div>}

      {!selected ? (
        <>
          <div className="sm-panel" style={{marginBottom:20}}>
            <div className="sm-panel-head">
              <div>
                <h3>Catálogo externo FlashTV</h3>
                <span className="sm-muted">
                  {providerSeries.length.toLocaleString('es-MX')} series disponibles
                </span>
              </div>
              <button className="sm-btn" onClick={loadProviderSeries} disabled={providerLoading}>
                <RefreshCw size={15}/> {providerLoading ? 'Cargando...' : 'Cargar / actualizar'}
              </button>
            </div>

            <input
              className="sm-search"
              style={{maxWidth:'100%',boxSizing:'border-box'}}
              placeholder="Buscar series por nombre..."
              value={providerSearch}
              onChange={e => {
                setProviderSearch(e.target.value);
                setProviderPage(1);
              }}
            />

            {providerError && <div className="sm-error">{providerError}</div>}

            {providerLoading ? (
              <p className="sm-muted">Consultando series de FlashTV...</p>
            ) : (
              <>
                <div className="sm-muted" style={{marginBottom:12}}>
                  {filteredProviderSeries.length.toLocaleString('es-MX')} resultados encontrados
                </div>

                <div className="sm-grid">
                  {paginatedProviderSeries.map(item => {
                    const id = String(item.series_id ?? item.id);
                    const name = item.name || item.title || 'Serie sin nombre';
                    const imported = importedProviderIds.has(id);

                    return (
                      <div className="sm-card" key={id}>
                        <div className="sm-poster">
                          {item.cover || item.cover_big ? (
                            <img
                              src={item.cover || item.cover_big}
                              alt={name}
                              onError={e => {e.currentTarget.style.display='none';}}
                            />
                          ) : <Tv size={42}/>}
                        </div>
                        <div className="sm-body">
                          <h3>{name}</h3>
                          <div className="sm-muted">
                            {item.releaseDate || item.release_date || item.year || 'Año no disponible'}
                          </div>
                          <button
                            className="sm-btn"
                            style={{width:'100%',marginTop:12}}
                            disabled={imported || importingSeriesId !== null}
                            onClick={() => importProviderSeries(item)}
                          >
                            {imported
                              ? 'Ya está en Alpha+'
                              : importingSeriesId === id
                                ? 'Importando...'
                                : '＋ Importar a Alpha+'}
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>

                {filteredProviderSeries.length > 0 && (
                  <div className="sm-actions" style={{justifyContent:'center',marginTop:18}}>
                    <button
                      className="sm-btn"
                      disabled={providerPage <= 1}
                      onClick={() => setProviderPage(p => p - 1)}
                    >
                      Anterior
                    </button>
                    <span className="sm-muted">
                      Página {providerPage} de {providerTotalPages}
                    </span>
                    <button
                      className="sm-btn"
                      disabled={providerPage >= providerTotalPages}
                      onClick={() => setProviderPage(p => p + 1)}
                    >
                      Siguiente
                    </button>
                  </div>
                )}
              </>
            )}
          </div>

          <div className="sm-toolbar">
            <div>
              <h2>Mi catálogo de series Alpha+</h2>
              <p>Administra tus series, temporadas y episodios propios.</p>
            </div>
            <div className="sm-actions">
              <button className="sm-btn" onClick={loadSeries} disabled={loading}>
                <RefreshCw size={15} /> Actualizar
              </button>
              <button className="sm-btn primary" onClick={() => setSeriesForm({
                title:'', description:'', poster_url:'', year:'', rating:'', category_id:''
              })}>
                <Plus size={16} /> Nueva serie
              </button>
            </div>
          </div>

          <input className="sm-search" placeholder="Buscar serie..." value={search} onChange={e => setSearch(e.target.value)} />

          {seriesForm && (
            <form className="sm-form" onSubmit={saveSeries}>
              <h3 className="sm-field full">{seriesForm.id ? 'Editar serie' : 'Registrar serie'}</h3>
              {field('Título *', seriesForm.title, v => setSeriesForm({...seriesForm,title:v}), {required:true,maxLength:255})}
              {field('Año', seriesForm.year, v => setSeriesForm({...seriesForm,year:v}), {type:'number',min:1900,max:2100})}
              {field('Calificación', seriesForm.rating, v => setSeriesForm({...seriesForm,rating:v}), {type:'number',min:0,max:10,step:0.1})}
              {field('URL del póster', seriesForm.poster_url, v => setSeriesForm({...seriesForm,poster_url:v}), {type:'url'})}
              <label className="sm-field full">Descripción
                <textarea value={seriesForm.description} onChange={e => setSeriesForm({...seriesForm,description:e.target.value})} />
              </label>
              <div className="sm-form-actions">
                <button type="button" className="sm-btn" onClick={() => setSeriesForm(null)}>Cancelar</button>
                <button className="sm-btn primary" disabled={saving}><Save size={15}/> Guardar serie</button>
              </div>
            </form>
          )}

          {loading ? <p>Cargando series...</p> : visibleSeries.length === 0 ? (
            <div className="sm-empty"><Tv size={38}/><h3>No hay series propias</h3><p>Registra una serie para comenzar.</p></div>
          ) : (
            <div className="sm-grid">
              {visibleSeries.map(item => (
                <div className="sm-card" key={item.id}>
                  <div className="sm-poster">
                    {item.poster_url ? <img src={item.poster_url} alt={item.title} onError={e => {e.currentTarget.style.display='none';}}/> : <Tv size={42}/>}
                  </div>
                  <div className="sm-body">
                    <h3>{item.title}</h3>
                    <div className="sm-muted">{item.year || 'Sin año'} · Calificación {item.rating ?? '—'}</div>
                    <span className={`sm-status ${item.is_active ? 'on':'off'}`}>{item.is_active ? 'Activa':'Inactiva'}</span>
                    <div className="sm-actions">
                      <button className="sm-btn primary" onClick={() => openSeries(item)}><Layers3 size={14}/> Temporadas</button>
                      <button className="sm-btn" onClick={() => setSeriesForm({...item,year:item.year ?? '',rating:item.rating ?? '',category_id:item.category_id ?? ''})}><Pencil size={14}/></button>
                      <button className="sm-btn" onClick={() => toggleStatus(item)} title="Cambiar estado">{item.is_active ? <EyeOff size={14}/> : <Eye size={14}/>}</button>
                      <button className="sm-btn danger" onClick={() => deleteSeries(item)} title="Eliminar"><Trash2 size={14}/></button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </>
      ) : (
        <>
          <div className="sm-toolbar">
            <div>
              <button className="sm-btn" onClick={() => {setSelected(null);setSelectedSeason(null);setError('');}}><ArrowLeft size={15}/> Volver a series</button>
              <h2 style={{marginTop:12}}>{selected.title}</h2>
              <p>Administración de temporadas y episodios</p>
            </div>
            <button className="sm-btn primary" onClick={() => setSeasonForm({season_number:seasons.length+1,title:''})}><Plus size={15}/> Agregar temporada</button>
          </div>

          {seasonForm && (
            <form className="sm-form" onSubmit={saveSeason}>
              <h3 className="sm-field full">{seasonForm.id ? 'Editar temporada' : 'Nueva temporada'}</h3>
              {field('Número de temporada *', seasonForm.season_number, v => setSeasonForm({...seasonForm,season_number:v}), {type:'number',min:1,required:true})}
              {field('Nombre', seasonForm.title || '', v => setSeasonForm({...seasonForm,title:v}), {maxLength:255})}
              <div className="sm-form-actions">
                <button type="button" className="sm-btn" onClick={() => setSeasonForm(null)}>Cancelar</button>
                <button className="sm-btn primary" disabled={saving}>Guardar temporada</button>
              </div>
            </form>
          )}

          <div className="sm-panel">
            <div className="sm-panel-head"><h3>Temporadas ({seasons.length})</h3></div>
            {seasons.length === 0 ? <p className="sm-muted">Esta serie todavía no tiene temporadas.</p> : (
              <div className="sm-list">
                {seasons.map(season => (
                  <div className="sm-row" key={season.id}>
                    <div><strong>{season.title || `Temporada ${season.season_number}`}</strong><span className="sm-muted">Temporada {season.season_number}</span></div>
                    <div className="sm-actions">
                      <button className="sm-btn primary" onClick={() => openSeason(season)}><Film size={14}/> Episodios</button>
                      <button className="sm-btn" onClick={() => setSeasonForm({...season})}><Pencil size={14}/></button>
                      <button className="sm-btn danger" onClick={() => deleteSeason(season)}><Trash2 size={14}/></button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {selectedSeason && (
            <div className="sm-panel">
              <div className="sm-panel-head">
                <div><h3>{selectedSeason.title || `Temporada ${selectedSeason.season_number}`}</h3><span className="sm-muted">Episodios: {episodes.length}</span></div>
                <div className="sm-actions">
                  <button className="sm-btn" onClick={() => setSelectedSeason(null)}>Cerrar</button>
                  <button className="sm-btn primary" onClick={() => setEpisodeForm({title:'',episode_number:episodes.length+1,description:'',duration:'',source_url:''})}><Plus size={15}/> Nuevo episodio</button>
                </div>
              </div>

              {episodeForm && (
                <form className="sm-form" onSubmit={saveEpisode}>
                  <h3 className="sm-field full">{episodeForm.id ? 'Editar episodio' : 'Registrar episodio'}</h3>
                  {field('Título *',episodeForm.title,v=>setEpisodeForm({...episodeForm,title:v}),{required:true,maxLength:255})}
                  {field('Número *',episodeForm.episode_number,v=>setEpisodeForm({...episodeForm,episode_number:v}),{type:'number',min:1,required:true})}
                  {field('Duración en segundos',episodeForm.duration ?? '',v=>setEpisodeForm({...episodeForm,duration:v}),{type:'number',min:1})}
                  {field('URL de reproducción',episodeForm.source_url || '',v=>setEpisodeForm({...episodeForm,source_url:v}),{type:'url'})}
                  <label className="sm-field full">Descripción
                    <textarea value={episodeForm.description || ''} onChange={e=>setEpisodeForm({...episodeForm,description:e.target.value})}/>
                  </label>
                  <div className="sm-form-actions">
                    <button type="button" className="sm-btn" onClick={()=>setEpisodeForm(null)}>Cancelar</button>
                    <button className="sm-btn primary" disabled={saving}>Guardar episodio</button>
                  </div>
                </form>
              )}

              {episodes.length === 0 ? <p className="sm-muted">No hay episodios registrados.</p> : (
                <div className="sm-list">
                  {episodes.map(ep => (
                    <div className="sm-row" key={ep.id}>
                      <div><strong>{ep.episode_number}. {ep.title}</strong><span className="sm-muted">{ep.duration ? `${Math.floor(ep.duration/60)} min` : 'Duración no indicada'}</span></div>
                      <div className="sm-actions">
                        <button className="sm-btn" onClick={()=>setEpisodeForm({...ep,duration:ep.duration ?? '',source_url:ep.source_url ?? '',description:ep.description ?? ''})}><Pencil size={14}/></button>
                        <button className="sm-btn danger" onClick={()=>deleteEpisode(ep)}><Trash2 size={14}/></button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}






