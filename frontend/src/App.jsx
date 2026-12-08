import { useEffect, useState } from 'react';
import SeriesModule from './SeriesModule';
import AdminModules from './AdminModules';
import {
  Activity, Clapperboard, Tv, Users, CalendarDays, Settings,
  LayoutDashboard, Search, Bell, Plus, Menu, Film, Layers3,
  RadioTower, ChevronLeft, ChevronRight, RefreshCw, X,
  Star, Filter, AlertCircle, Pencil, Trash2, Eye, EyeOff,
  Save, Database, Server
} from 'lucide-react';

const API = 'http://127.0.0.1:8000';

const sections = [
  { id: 'dashboard', label: 'Resumen', icon: LayoutDashboard },
  { id: 'movies', label: 'Películas', icon: Clapperboard },
  { id: 'series', label: 'Series y episodios', icon: Tv },
  { id: 'channels', label: 'Canales de TV', icon: RadioTower },
  { id: 'users', label: 'Usuarios y suscripciones', icon: Users },
  { id: 'epg', label: 'Programación EPG', icon: CalendarDays },
  { id: 'settings', label: 'Configuración', icon: Settings }
];

const titles = {
  dashboard: 'Resumen general',
  movies: 'Películas',
  series: 'Series y episodios',
  channels: 'Canales de televisión',
  users: 'Usuarios y suscripciones',
  epg: 'Programación EPG',
  settings: 'Configuración'
};

const emptyForm = {
  title: '',
  description: '',
  poster_url: '',
  year: '',
  rating: '',
  category_id: '',
  source_url: '',
};

function App() {
  const [active, setActive] = useState('dashboard');
  const [apiStatus, setApiStatus] = useState('Comprobando API...');
  const [providerStatus, setProviderStatus] = useState(false);
  const [databaseStatus, setDatabaseStatus] = useState(false);
  const [mobileMenu, setMobileMenu] = useState(false);

  // Estadísticas externas
  const [movieCount, setMovieCount] = useState(null);
  const [categoryCount, setCategoryCount] = useState(null);

  // Catálogo FlashTV
  const [movies, setMovies] = useState([]);
  const [categories, setCategories] = useState([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalMovies, setTotalMovies] = useState(0);
  const [searchInput, setSearchInput] = useState('');
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('');
  const [year, setYear] = useState('');
  const [loadingMovies, setLoadingMovies] = useState(false);
  const [movieError, setMovieError] = useState('');
  const [selectedMovie, setSelectedMovie] = useState(null);
  const [importingMovieId, setImportingMovieId] = useState(null);

  // Catálogo propio Alpha+
  const [movieMode, setMovieMode] = useState('provider');
  const [ownMovies, setOwnMovies] = useState([]);
  const [loadingOwnMovies, setLoadingOwnMovies] = useState(false);
  const [ownMovieError, setOwnMovieError] = useState('');
  const [ownSearch, setOwnSearch] = useState('');
  const [ownActive, setOwnActive] = useState('');

  // Formulario
  const [showMovieForm, setShowMovieForm] = useState(false);
  const [editingMovie, setEditingMovie] = useState(null);
  const [savingMovie, setSavingMovie] = useState(false);
  const [movieForm, setMovieForm] = useState(emptyForm);

  // Confirmación de eliminación
  const [deletingMovie, setDeletingMovie] = useState(null);

  // Comprobar API, proveedor y base de datos
  useEffect(() => {
    checkSystem();
  }, []);

  const checkSystem = async () => {
    try {
      const response = await fetch(`${API}/api/health`);
      if (!response.ok) throw new Error();
      setApiStatus('API conectada');
    } catch {
      setApiStatus('API desconectada');
    }

    try {
      const response = await fetch(`${API}/api/provider/status`);
      const data = await response.json();
      setProviderStatus(data.authenticated === true);
    } catch {
      setProviderStatus(false);
    }

    try {
      const response = await fetch(`${API}/api/database/status`);
      const data = await response.json();
      setDatabaseStatus(data.connected === true);
    } catch {
      setDatabaseStatus(false);
    }
  };

  // Estadísticas del catálogo FlashTV
  useEffect(() => {
    fetch(`${API}/api/catalog/movies?page=1&per_page=1`)
      .then(response => {
        if (!response.ok) throw new Error();
        return response.json();
      })
      .then(data => setMovieCount(data.total))
      .catch(() => setMovieCount(null));

    fetch(`${API}/api/catalog/movies/categories`)
      .then(response => {
        if (!response.ok) throw new Error();
        return response.json();
      })
      .then(data => setCategoryCount(Array.isArray(data) ? data.length : null))
      .catch(() => setCategoryCount(null));
  }, []);

  // Cargar categorías externas
  useEffect(() => {
    if (active !== 'movies' || categories.length > 0) return;

    fetch(`${API}/api/catalog/movies/categories`)
      .then(response => {
        if (!response.ok) throw new Error();
        return response.json();
      })
      .then(data => setCategories(Array.isArray(data) ? data : []))
      .catch(() => setMovieError('No se pudieron cargar las categorías.'));
  }, [active, categories.length]);

  // Consultar películas FlashTV
  const loadMovies = async (pageNumber = page) => {
    setLoadingMovies(true);
    setMovieError('');

    try {
      const params = new URLSearchParams({
        page: String(pageNumber),
        per_page: '50'
      });

      if (search.trim()) params.set('search', search.trim());
      if (category) params.set('category_id', category);
      if (year) params.set('year', year);

      const response = await fetch(
        `${API}/api/catalog/movies?${params.toString()}`
      );

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.detail || 'Error al consultar las películas.');
      }

      const data = await response.json();

      setMovies(Array.isArray(data.data) ? data.data : []);
      setTotalMovies(data.total || 0);
      setTotalPages(Math.max(data.total_pages || 1, 1));
      setPage(data.page || pageNumber);
    } catch (error) {
      setMovies([]);
      setMovieError(error.message || 'No fue posible cargar el catálogo.');
    } finally {
      setLoadingMovies(false);
    }
  };

  useEffect(() => {
    if (active === 'movies' && movieMode === 'provider') {
      loadMovies(page);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active, movieMode, page, search, category, year]);

  // Consultar películas propias Alpha+
  const loadOwnMovies = async () => {
    setLoadingOwnMovies(true);
    setOwnMovieError('');

    try {
      const params = new URLSearchParams({
        page: '1',
        per_page: '100'
      });

      if (ownSearch.trim()) params.set('search', ownSearch.trim());
      if (ownActive !== '') params.set('active', ownActive);

      const response = await fetch(
        `${API}/api/admin/movies?${params.toString()}`
      );

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || 'No se pudieron consultar las películas.');
      }

      const data = await response.json();
      setOwnMovies(Array.isArray(data) ? data : []);
    } catch (error) {
      setOwnMovieError(error.message);
      setOwnMovies([]);
    } finally {
      setLoadingOwnMovies(false);
    }
  };

  // Importar pelicula desde FlashTV a Alpha+
  const importExternalMovie = async movie => {
    if (!movie?.stream_id || importingMovieId !== null) return;

    setImportingMovieId(movie.stream_id);

    try {
      const response = await fetch(
        `${API}/api/admin/movies/import/${movie.stream_id}`,
        { method: 'POST' }
      );

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        throw new Error(
          data.detail || 'No fue posible importar la pelicula.'
        );
      }

      alert(`"${movie.name}" se importo correctamente a Alpha+.`);

      await loadOwnMovies();
    } catch (error) {
      alert(error.message);
    } finally {
      setImportingMovieId(null);
    }
  };

  useEffect(() => {
    if (active === 'movies' && movieMode === 'own') {
      loadOwnMovies();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active, movieMode, ownSearch, ownActive]);

  // Búsqueda del catálogo FlashTV
  const applySearch = event => {
    event.preventDefault();
    setPage(1);
    setSearch(searchInput);
  };

  const clearFilters = () => {
    setSearchInput('');
    setSearch('');
    setCategory('');
    setYear('');
    setPage(1);
  };

  const changePage = newPage => {
    if (newPage < 1 || newPage > totalPages) return;
    setPage(newPage);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  // Abrir formulario para nueva película
  const openCreateForm = () => {
    setEditingMovie(null);
    setMovieForm({ ...emptyForm });
    setShowMovieForm(true);
  };

  // Abrir formulario para editar
  const openEditForm = movie => {
    setEditingMovie(movie);
    setMovieForm({
      title: movie.title || '',
      description: movie.description || '',
      poster_url: movie.poster_url || '',
      year: movie.year ?? '',
      rating: movie.rating ?? '',
      category_id: movie.category_id ?? '',
      source_url: '',
      source_type: 'own'
    });
    setShowMovieForm(true);
  };

  const closeMovieForm = () => {
    if (savingMovie) return;
    setShowMovieForm(false);
    setEditingMovie(null);
    setMovieForm({ ...emptyForm });
  };

  const updateForm = event => {
    const { name, value } = event.target;
    setMovieForm(previous => ({
      ...previous,
      [name]: value
    }));
  };

  // Guardar película: POST o PUT
  const saveMovie = async event => {
    event.preventDefault();
    setSavingMovie(true);
    setOwnMovieError('');

    const payload = {
      title: movieForm.title.trim(),
      description: movieForm.description.trim() || null,
      poster_url: movieForm.poster_url.trim() || null,
      year: movieForm.year === '' ? null : Number(movieForm.year),
      rating: movieForm.rating === '' ? null : Number(movieForm.rating),
      category_id: movieForm.category_id === '' ? null : Number(movieForm.category_id),
      source_url: movieForm.source_url.trim() || null,
    };

    try {
      const isEditing = Boolean(editingMovie);
      const url = isEditing
        ? `${API}/api/admin/movies/${editingMovie.id}`
        : `${API}/api/admin/movies`;

      const response = await fetch(url, {
        method: isEditing ? 'PUT' : 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'application/json'
        },
        body: JSON.stringify(payload)
      });

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        const detail = Array.isArray(data.detail)
          ? data.detail.map(item => item.msg).join(', ')
          : data.detail;
        throw new Error(detail || 'No fue posible guardar la película.');
      }

      await response.json();
      setShowMovieForm(false);
      setEditingMovie(null);
      setMovieForm({ ...emptyForm });
      await loadOwnMovies();
    } catch (error) {
      setOwnMovieError(error.message);
    } finally {
      setSavingMovie(false);
    }
  };

  // Activar o desactivar película
  const toggleMovieStatus = async movie => {
    try {
      const response = await fetch(
        `${API}/api/admin/movies/${movie.id}/status`,
        { method: 'PATCH' }
      );

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || 'No se pudo cambiar el estado.');
      }

      await loadOwnMovies();
    } catch (error) {
      setOwnMovieError(error.message);
    }
  };

  // Eliminar película
  const confirmDeleteMovie = async () => {
    if (!deletingMovie) return;

    try {
      const response = await fetch(
        `${API}/api/admin/movies/${deletingMovie.id}`,
        { method: 'DELETE' }
      );

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || 'No se pudo eliminar la película.');
      }

      setDeletingMovie(null);
      await loadOwnMovies();
    } catch (error) {
      setOwnMovieError(error.message);
      setDeletingMovie(null);
    }
  };

  return (
    <div className="app-shell">
      <style>{`
        .admin-tabs {
          display: flex;
          gap: 10px;
          flex-wrap: wrap;
          margin-bottom: 22px;
        }
        .admin-tab {
          display: inline-flex;
          align-items: center;
          gap: 9px;
          padding: 12px 17px;
          border: 1px solid var(--border-color, #303746);
          border-radius: 10px;
          background: var(--card-bg, #171e2b);
          color: var(--text-secondary, #aab3c5);
          cursor: pointer;
          font-weight: 600;
        }
        .admin-tab.active {
          color: #fff;
          background: #2563eb;
          border-color: #2563eb;
        }
        .own-toolbar {
          display: flex;
          justify-content: space-between;
          align-items: center;
          gap: 15px;
          flex-wrap: wrap;
          margin-bottom: 20px;
        }
        .own-toolbar h2 { margin: 0 0 5px; }
        .own-toolbar p { margin: 0; opacity: .7; }
        .own-filters {
          display: flex;
          gap: 10px;
          flex-wrap: wrap;
          margin-bottom: 20px;
        }
        .own-filters input, .own-filters select,
        .movie-form input, .movie-form textarea,
        .movie-form select {
          min-width: 0;
          width: 100%;
          padding: 11px 13px;
          border-radius: 8px;
          border: 1px solid #394354;
          background: #111827;
          color: #f3f4f6;
          outline: none;
        }
        .own-filters input { flex: 1; min-width: 200px; }
        .own-filters select { width: 180px; }
        .own-movie-grid {
          display: grid;
          grid-template-columns: repeat(auto-fill, minmax(190px, 1fr));
          gap: 18px;
        }
        .own-movie-card {
          min-width: 0;
          overflow: hidden;
          border: 1px solid #303b4d;
          border-radius: 12px;
          background: #171e2b;
        }
        .own-poster {
          height: 245px;
          background: #101827;
          display: flex;
          justify-content: center;
          align-items: center;
          overflow: hidden;
        }
        .own-poster img {
          width: 100%;
          height: 100%;
          object-fit: cover;
        }
        .own-poster-fallback { opacity: .35; }
        .own-movie-body { padding: 12px; }
        .own-movie-body h3 {
          margin: 0 0 7px;
          font-size: 15px;
          overflow-wrap: anywhere;
        }
        .own-movie-meta {
          display: flex;
          justify-content: space-between;
          font-size: 12px;
          opacity: .75;
          margin-bottom: 12px;
        }
        .own-status {
          display: inline-block;
          padding: 4px 8px;
          border-radius: 20px;
          font-size: 11px;
          font-weight: 700;
          margin-bottom: 12px;
        }
        .own-status.on { background: #123b2c; color: #4ade80; }
        .own-status.off { background: #452525; color: #fca5a5; }
        .own-actions {
          display: flex;
          gap: 7px;
          flex-wrap: wrap;
        }
        .own-action {
          flex: 1;
          min-width: 65px;
          border: 1px solid #394354;
          background: #202b3c;
          color: #e5e7eb;
          border-radius: 7px;
          padding: 8px 6px;
          cursor: pointer;
          display: inline-flex;
          align-items: center;
          justify-content: center;
          gap: 5px;
          font-size: 12px;
        }
        .own-action.danger { color: #fca5a5; }
        .own-action:hover { filter: brightness(1.25); }
        .form-overlay {
          position: fixed;
          inset: 0;
          z-index: 1000;
          background: rgba(0,0,0,.75);
          display: flex;
          align-items: center;
          justify-content: center;
          padding: 18px;
          overflow-y: auto;
        }
        .form-dialog {
          width: min(650px, 100%);
          max-height: 92vh;
          overflow-y: auto;
          background: #171e2b;
          color: #f3f4f6;
          border: 1px solid #394354;
          border-radius: 15px;
          padding: 24px;
          box-shadow: 0 20px 70px rgba(0,0,0,.5);
        }
        .form-heading {
          display: flex;
          align-items: center;
          justify-content: space-between;
          margin-bottom: 20px;
        }
        .form-heading h2 { margin: 0; }
        .form-close {
          background: transparent;
          color: #fff;
          border: 0;
          cursor: pointer;
        }
        .movie-form {
          display: grid;
          grid-template-columns: 1fr 1fr;
          gap: 14px;
        }
        .movie-form label {
          display: flex;
          flex-direction: column;
          gap: 7px;
          font-size: 13px;
          color: #cbd5e1;
        }
        .movie-form .full { grid-column: 1 / -1; }
        .movie-form textarea { min-height: 85px; resize: vertical; }
        .form-footer {
          display: flex;
          justify-content: flex-end;
          gap: 10px;
          margin-top: 20px;
        }
        .form-footer button {
          padding: 11px 17px;
          border-radius: 8px;
          cursor: pointer;
          border: 1px solid #394354;
        }
        .form-cancel { background: #202b3c; color: #fff; }
        .form-save {
          background: #2563eb;
          border-color: #2563eb !important;
          color: white;
        }
        .delete-dialog {
          width: min(420px, 100%);
          background: #171e2b;
          color: white;
          padding: 25px;
          border-radius: 14px;
          border: 1px solid #394354;
        }
        .delete-dialog p { opacity: .75; line-height: 1.5; }
        .delete-actions {
          display: flex;
          justify-content: flex-end;
          gap: 10px;
          margin-top: 20px;
        }
        .delete-actions button {
          padding: 10px 15px;
          border-radius: 8px;
          cursor: pointer;
          border: 1px solid #394354;
          background: #202b3c;
          color: white;
        }
        .delete-actions .confirm-delete {
          background: #dc2626;
          border-color: #dc2626;
        }
        .own-empty {
          padding: 45px 20px;
          text-align: center;
          border: 1px dashed #394354;
          border-radius: 12px;
          color: #aab3c5;
        }
        .own-error {
          display: flex;
          gap: 10px;
          align-items: center;
          background: #451f27;
          color: #fecaca;
          border: 1px solid #7f2939;
          padding: 12px 15px;
          border-radius: 9px;
          margin-bottom: 18px;
        }
        @media(max-width: 600px) {
          .movie-form { grid-template-columns: 1fr; }
          .movie-form .full { grid-column: auto; }
          .form-dialog { padding: 17px; }
          .own-filters select { width: 100%; }
        }
      `}</style>

      <aside className={`sidebar ${mobileMenu ? 'open' : ''}`}>
        <div className="brand">
          <div className="brand-mark">A+</div>
          <div>
            <strong>ALPHA<span>+</span></strong>
            <small>ADMINISTRACIÓN</small>
          </div>
        </div>

        <div className="nav-caption">MENÚ PRINCIPAL</div>

        <nav>
          {sections.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              className={`nav-link ${active === id ? 'active' : ''}`}
              onClick={() => {
                setActive(id);
                setMobileMenu(false);
              }}
            >
              <Icon size={18} />
              <span>{label}</span>
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className={`status-dot ${apiStatus === 'API conectada' ? '' : 'offline'}`} />
          <span>{apiStatus}</span>
          <small>v0.5.0</small>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <button
            className="menu-toggle"
            onClick={() => setMobileMenu(!mobileMenu)}
          >
            <Menu />
          </button>

          <div className="crumb">
            Alpha+ <span>/</span> {titles[active]}
          </div>

          <div className="top-actions">
            <button className="icon-button" aria-label="Notificaciones">
              <Bell size={18} />
            </button>
            <div className="admin-avatar">AD</div>
            <div className="admin-label">
              <strong>Administrador</strong>
              <small>Panel de control</small>
            </div>
          </div>
        </header>

        <section className="page-wrap">
          <div className="page-heading">
            <div>
              <div className="eyebrow">PLATAFORMA DE ENTRETENIMIENTO</div>
              <h1>{titles[active]}</h1>
              <p>Administra y organiza el contenido de Alpha+ desde un solo lugar.</p>
            </div>

            {active === 'movies' && movieMode === 'own' && (
              <button className="primary-button" onClick={openCreateForm}>
                <Plus size={17} /> Agregar película
              </button>
            )}
          </div>

          {/* DASHBOARD */}
          {active === 'dashboard' && (
            <>
              <div className="welcome-panel">
                <div>
                  <div className="welcome-tag">
                    <Activity size={14} /> CENTRO DE CONTROL
                  </div>
                  <h2>Bienvenido a Alpha+</h2>
                  <p>
                    Desde aquí puedes administrar el catálogo, los usuarios y
                    la programación de televisión.
                  </p>
                </div>
                <div className="welcome-symbol">
                  <Film size={58} />
                </div>
              </div>

              <div className="section-title">
                <h2>Vista general</h2>
                <span>Datos consultados del proveedor</span>
              </div>

              <div className="stats-grid">
                <Stat
                  icon={Clapperboard}
                  label="Películas FlashTV"
                  value={movieCount === null ? '—' : movieCount.toLocaleString('es-MX')}
                  note="Catálogo externo"
                />
                <Stat
                  icon={Layers3}
                  label="Categorías"
                  value={categoryCount === null ? '—' : categoryCount}
                  note="Categorías externas"
                />
                <Stat
                  icon={RadioTower}
                  label="Proveedor"
                  value={providerStatus ? 'Activo' : '—'}
                  note={providerStatus ? 'Xtream Codes conectado' : 'Sin conexión'}
                />
                <Stat
                  icon={Database}
                  label="Base de datos"
                  value={databaseStatus ? 'Conectada' : 'Desconectada'}
                  note="Base de datos Alpha+"
                />
              </div>

              <div className="lower-grid">
                <div className="panel-card">
                  <div className="card-heading">
                    <h3>Accesos rápidos</h3>
                    <span>Administración</span>
                  </div>
                  <div className="quick-grid">
                    <Quick icon={Clapperboard} label="Administrar películas" onClick={() => setActive('movies')} />
                    <Quick icon={Layers3} label="Gestionar series" onClick={() => setActive('series')} />
                    <Quick icon={RadioTower} label="Gestionar canales" onClick={() => setActive('channels')} />
                    <Quick icon={CalendarDays} label="Actualizar programación" onClick={() => setActive('epg')} />
                  </div>
                </div>

                <div className="panel-card">
                  <div className="card-heading">
                    <h3>Estado del sistema</h3>
                    <span>Conexión</span>
                  </div>
                  <SystemRow label="API REST" detail={apiStatus} active={apiStatus === 'API conectada'} />
                  <SystemRow label="Proveedor FlashTV" detail={providerStatus ? 'Autenticado correctamente' : 'Sin conexión'} active={providerStatus} />
                  <SystemRow label="Base de datos Alpha+" detail={databaseStatus ? 'Conectada correctamente' : 'Sin conexión'} active={databaseStatus} />
                </div>
              </div>
            </>
          )}

          {/* MÓDULO DE PELÍCULAS */}
          {active === 'movies' && (
            <div className="catalog-section">
              <div className="admin-tabs">
                <button
                  className={`admin-tab ${movieMode === 'provider' ? 'active' : ''}`}
                  onClick={() => setMovieMode('provider')}
                >
                  <Server size={17} /> Catálogo FlashTV
                </button>
                <button
                  className={`admin-tab ${movieMode === 'own' ? 'active' : ''}`}
                  onClick={() => setMovieMode('own')}
                >
                  <Database size={17} /> Mi catálogo Alpha+
                </button>
              </div>

              {/* CATÁLOGO EXTERNO */}
              {movieMode === 'provider' && (
                <>
                  <div className="catalog-toolbar">
                    <div>
                      <h2>Catálogo de películas FlashTV</h2>
                      <p>
                        {totalMovies.toLocaleString('es-MX')} películas disponibles
                        en el proveedor
                      </p>
                    </div>
                    <button
                      className="secondary-button"
                      onClick={() => loadMovies(page)}
                      disabled={loadingMovies}
                    >
                      <RefreshCw size={15} className={loadingMovies ? 'spin' : ''} />
                      Actualizar
                    </button>
                  </div>

                  <form className="filters-panel" onSubmit={applySearch}>
                    <div className="search-box">
                      <Search size={17} />
                      <input
                        value={searchInput}
                        onChange={event => setSearchInput(event.target.value)}
                        placeholder="Buscar película por nombre..."
                      />
                      {searchInput && (
                        <button type="button" onClick={() => {
                          setSearchInput('');
                          setSearch('');
                          setPage(1);
                        }}>
                          <X size={15} />
                        </button>
                      )}
                    </div>

                    <select
                      value={category}
                      onChange={event => {
                        setCategory(event.target.value);
                        setPage(1);
                      }}
                    >
                      <option value="">Todas las categorías</option>
                      {categories.map(item => (
                        <option key={item.category_id} value={item.category_id}>
                          {item.category_name}
                        </option>
                      ))}
                    </select>

                    <input
                      className="year-filter"
                      type="number"
                      min="1900"
                      max="2100"
                      placeholder="Año"
                      value={year}
                      onChange={event => {
                        setYear(event.target.value);
                        setPage(1);
                      }}
                    />

                    <button className="primary-button filter-button" type="submit">
                      <Filter size={15} /> Buscar
                    </button>

                    <button className="secondary-button clear-button" type="button" onClick={clearFilters}>
                      Limpiar
                    </button>
                  </form>

                  {movieError && (
                    <div className="error-message">
                      <AlertCircle size={18} />
                      <span>{movieError}</span>
                    </div>
                  )}

                  {loadingMovies ? (
                    <div className="loading-state">
                      <RefreshCw className="spin" size={30} />
                      <strong>Cargando películas...</strong>
                      <span>Consultando el catálogo del proveedor</span>
                    </div>
                  ) : movies.length === 0 ? (
                    <div className="empty-state">
                      <div className="empty-icon"><Film /></div>
                      <h2>No se encontraron películas</h2>
                      <p>Prueba con otro nombre o modifica los filtros de búsqueda.</p>
                    </div>
                  ) : (
                    <>
                      <div className="results-caption">
                        <span>
                          Mostrando {movies.length} de {totalMovies.toLocaleString('es-MX')} resultados
                        </span>
                        <span>Página {page} de {totalPages}</span>
                      </div>

                      <div className="movies-grid">
                        {movies.map(movie => (
                          <MovieCard
                            key={movie.stream_id}
                            movie={movie}
                            onClick={() => setSelectedMovie(movie)}
                            onImport={() => importExternalMovie(movie)}
                            importing={importingMovieId === movie.stream_id}
                          />
                        ))}
                      </div>

                      <div className="pagination">
                        <button
                          className="page-button"
                          disabled={page <= 1 || loadingMovies}
                          onClick={() => changePage(page - 1)}
                        >
                          <ChevronLeft size={17} /> Anterior
                        </button>

                        <span>
                          Página <strong>{page}</strong> de {totalPages}
                        </span>

                        <button
                          className="page-button"
                          disabled={page >= totalPages || loadingMovies}
                          onClick={() => changePage(page + 1)}
                        >
                          Siguiente <ChevronRight size={17} />
                        </button>
                      </div>
                    </>
                  )}
                </>
              )}

              {/* CATÁLOGO PROPIO */}
              {movieMode === 'own' && (
                <>
                  <div className="own-toolbar">
                    <div>
                      <h2>Mi catálogo Alpha+</h2>
                      <p>Administra las películas almacenadas en tu propia base de datos.</p>
                    </div>
                    <button
                      className="secondary-button"
                      onClick={loadOwnMovies}
                      disabled={loadingOwnMovies}
                    >
                      <RefreshCw size={15} className={loadingOwnMovies ? 'spin' : ''} />
                      Actualizar
                    </button>
                  </div>

                  <div className="own-filters">
                    <input
                      value={ownSearch}
                      onChange={event => setOwnSearch(event.target.value)}
                      placeholder="Buscar película por título..."
                    />
                    <select
                      value={ownActive}
                      onChange={event => setOwnActive(event.target.value)}
                    >
                      <option value="">Todos los estados</option>
                      <option value="true">Activas</option>
                      <option value="false">Inactivas</option>
                    </select>
                  </div>

                  {ownMovieError && (
                    <div className="own-error">
                      <AlertCircle size={18} />
                      {ownMovieError}
                    </div>
                  )}

                  {loadingOwnMovies ? (
                    <div className="loading-state">
                      <RefreshCw className="spin" size={30} />
                      <strong>Cargando catálogo propio...</strong>
                      <span>Consultando la base de datos Alpha+</span>
                    </div>
                  ) : ownMovies.length === 0 ? (
                    <div className="own-empty">
                      <Film size={42} />
                      <h2>No hay películas registradas</h2>
                      <p>Agrega tu primera película para comenzar tu catálogo propio.</p>
                      <button className="primary-button" onClick={openCreateForm}>
                        <Plus size={17} /> Agregar película
                      </button>
                    </div>
                  ) : (
                    <>
                      <div className="results-caption">
                        <span>{ownMovies.length} películas encontradas en Alpha+</span>
                        <span>Base de datos propia</span>
                      </div>

                      <div className="own-movie-grid">
                        {ownMovies.map(movie => (
                          <div className="own-movie-card" key={movie.id}>
                            <div className="own-poster">
                              {movie.poster_url ? (
                                <img
                                  src={movie.poster_url}
                                  alt={movie.title}
                                  loading="lazy"
                                  onError={event => {
                                    event.currentTarget.style.display = 'none';
                                  }}
                                />
                              ) : (
                                <div className="own-poster-fallback">
                                  <Film size={45} />
                                </div>
                              )}
                            </div>

                            <div className="own-movie-body">
                              <h3 title={movie.title}>{movie.title}</h3>

                              <div className="own-movie-meta">
                                <span>{movie.year || 'Sin año'}</span>
                                <span>
                                  <Star size={12} /> {movie.rating ?? '—'}
                                </span>
                              </div>

                              <span className={`own-status ${movie.is_active ? 'on' : 'off'}`}>
                                {movie.is_active ? 'Activa' : 'Inactiva'}
                              </span>

                              <div className="own-actions">
                                <button
                                  className="own-action"
                                  title="Editar película"
                                  onClick={() => openEditForm(movie)}
                                >
                                  <Pencil size={14} /> Editar
                                </button>

                                <button
                                  className="own-action"
                                  title={movie.is_active ? 'Desactivar' : 'Activar'}
                                  onClick={() => toggleMovieStatus(movie)}
                                >
                                  {movie.is_active
                                    ? <><EyeOff size={14} /> Desactivar</>
                                    : <><Eye size={14} /> Activar</>}
                                </button>

                                <button
                                  className="own-action danger"
                                  title="Eliminar película"
                                  onClick={() => setDeletingMovie(movie)}
                                >
                                  <Trash2 size={14} />
                                </button>
                              </div>
                            </div>
                          </div>
                        ))}
                      </div>
                    </>
                  )}
                </>
              )}
            </div>
          )}

          {/* MÓDULO DE SERIES */}
          {active === 'series' && <SeriesModule API={API} />}

          {/* HU-15, HU-16 y HU-17: módulos administrativos */}
          {['channels', 'users', 'epg'].includes(active) && (
            <AdminModules API={API} kind={active} />
          )}
          {active === 'settings' && (
            <div className="empty-state"><div className="empty-icon"><Settings /></div><h2>Configuración</h2><p>Configuración general de Alpha+.</p><div className="module-note">Módulo de configuración pendiente de alcance.</div></div>
          )}
        </section>
      </main>
      {/* MODAL DE DETALLE FLASH TV */}
      {selectedMovie && (
        <div className="modal-overlay" onClick={() => setSelectedMovie(null)}>
          <div className="movie-modal" onClick={event => event.stopPropagation()}>
            <button className="modal-close" onClick={() => setSelectedMovie(null)}>
              <X size={20} />
            </button>
            <div className="modal-content">
              {selectedMovie.stream_icon && (
                <img
                  className="modal-poster"
                  src={selectedMovie.stream_icon}
                  alt={selectedMovie.name}
                />
              )}
              <div>
                <span className="movie-year">{selectedMovie.year || 'Año no disponible'}</span>
                <h2>{selectedMovie.name}</h2>
                <div className="movie-rating">
                  <Star size={15} /> {selectedMovie.rating || 'Sin calificación'}
                </div>
                <p>{selectedMovie.plot || 'Sin descripción disponible.'}</p>
                <div className="movie-meta">
                  <span>Género: {selectedMovie.genre || 'No disponible'}</span>
                  <span>Duración: {selectedMovie.episode_run_time || '—'} min</span>
                </div>
                <small className="readonly-note">
                  Catálogo de proveedor · Consulta de solo lectura
                </small>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* FORMULARIO CREAR / EDITAR */}
      {showMovieForm && (
        <div className="form-overlay" onClick={closeMovieForm}>
          <div className="form-dialog" onClick={event => event.stopPropagation()}>
            <div className="form-heading">
              <h2>{editingMovie ? 'Editar película' : 'Agregar película'}</h2>
              <button className="form-close" onClick={closeMovieForm}>
                <X size={21} />
              </button>
            </div>

            <form className="movie-form" onSubmit={saveMovie}>
              <label className="full">
                Título *
                <input
                  name="title"
                  value={movieForm.title}
                  onChange={updateForm}
                  placeholder="Nombre de la película"
                  maxLength={255}
                  required
                />
              </label>

              <label>
                Año
                <input
                  name="year"
                  type="number"
                  min="1900"
                  max="2100"
                  value={movieForm.year}
                  onChange={updateForm}
                  placeholder="2026"
                />
              </label>

              <label>
                Calificación
                <input
                  name="rating"
                  type="number"
                  min="0"
                  max="10"
                  step="0.1"
                  value={movieForm.rating}
                  onChange={updateForm}
                  placeholder="8.5"
                />
              </label>

              <label className="full">
                URL del póster
                <input
                  name="poster_url"
                  type="url"
                  value={movieForm.poster_url}
                  onChange={updateForm}
                  placeholder="https://..."
                />
              </label>

              <label className="full">
                Descripción
                <textarea
                  name="description"
                  value={movieForm.description}
                  onChange={updateForm}
                  placeholder="Descripción de la película..."
                />
              </label>

              <label className="full">
                URL de reproducción autorizada (opcional)
                <input
                  name="source_url"
                  type="url"
                  value={movieForm.source_url}
                  onChange={updateForm}
                  placeholder="https://..."
                />
              </label>

              <div className="full">
                <small style={{ color: '#94a3b8' }}>
                  El contenido se guardará en el catálogo propio de Alpha+.
                </small>
              </div>

              <div className="full form-footer">
                <button
                  type="button"
                  className="form-cancel"
                  onClick={closeMovieForm}
                  disabled={savingMovie}
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  className="form-save"
                  disabled={savingMovie}
                >
                  <Save size={15} />
                  {savingMovie ? 'Guardando...' : editingMovie ? 'Guardar cambios' : 'Registrar película'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* CONFIRMAR ELIMINACIÓN */}
      {deletingMovie && (
        <div className="form-overlay" onClick={() => setDeletingMovie(null)}>
          <div className="delete-dialog" onClick={event => event.stopPropagation()}>
            <h2>¿Eliminar película?</h2>
            <p>
              ¿Estás seguro de que deseas eliminar
              {' '}<strong>{deletingMovie.title}</strong>
              {' '}del catálogo propio de Alpha+? Esta acción no se puede deshacer.
            </p>
            <div className="delete-actions">
              <button onClick={() => setDeletingMovie(null)}>
                Cancelar
              </button>
              <button className="confirm-delete" onClick={confirmDeleteMovie}>
                <Trash2 size={15} /> Eliminar
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function Stat({ icon: Icon, label, value, note }) {
  return (
    <div className="stat-card">
      <div className="stat-top">
        <span>{label}</span>
        <div className="stat-icon"><Icon size={19} /></div>
      </div>
      <strong className="stat-value">{value}</strong>
      <small>{note}</small>
    </div>
  );
}

function Quick({ icon: Icon, label, onClick }) {
  return (
    <button className="quick-link" onClick={onClick}>
      <Icon size={19} />
      <span>{label}</span>
      <span className="quick-arrow">↗</span>
    </button>
  );
}

function SystemRow({ label, detail, active }) {
  return (
    <div className="system-row">
      <span className={`system-indicator ${active ? '' : 'pending'}`} />
      <div>
        <strong>{label}</strong>
        <small>{detail}</small>
      </div>
    </div>
  );
}

function MovieCard({ movie, onClick, onImport, importing }) {
  return (
    <div className="movie-card">
      <button
        type="button"
        onClick={onClick}
        aria-label={`Ver detalles de ${movie.name}`}
        style={{
          display: 'block',
          width: '100%',
          padding: 0,
          border: 0,
          background: 'transparent',
          color: 'inherit',
          textAlign: 'left',
          cursor: 'pointer'
        }}
      >
        <div className="movie-poster">
          {movie.stream_icon ? (
            <img
              src={movie.stream_icon}
              alt={movie.name}
              loading="lazy"
              onError={event => {
                event.currentTarget.style.display = 'none';
              }}
            />
          ) : (
            <div className="poster-fallback">
              <Film size={34} />
            </div>
          )}
          <span className="poster-year">{movie.year || 'N/A'}</span>
        </div>

        <div className="movie-info">
          <strong title={movie.name}>{movie.name}</strong>
          <div className="movie-card-meta">
            <span>{movie.genre?.split(',')[0] || 'Pelicula'}</span>
            <span><Star size={12} /> {movie.rating || '—'}</span>
          </div>
        </div>
      </button>

      <button
        type="button"
        onClick={onImport}
        disabled={importing}
        style={{
          display: 'flex',
          width: 'calc(100% - 20px)',
          margin: '10px',
          padding: '10px',
          justifyContent: 'center',
          alignItems: 'center',
          gap: '8px',
          border: 'none',
          borderRadius: '8px',
          background: importing ? '#475569' : '#2563eb',
          color: '#fff',
          fontWeight: 600,
          cursor: importing ? 'wait' : 'pointer',
          opacity: importing ? 0.75 : 1
        }}
      >
        <Plus size={16} />
        {importing ? 'Importando...' : 'Importar a ALPHA+'}
      </button>
    </div>
  );
}
export default App;






