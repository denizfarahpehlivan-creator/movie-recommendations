import './App.css'
//usestate=keep states update it and render it
import {useEffect , useState } from 'react'
import MoviePoster from './MoviePoster'
import MyRatings from './MyRatings'

export default function App() {

  const [movieSearchResults, setMovieSearchResults] = useState(null)
  const [movieSearchError, setMovieSearchError] = useState('')
  const [selectedMovie, setSelectedMovie] = useState(null)
  const [isSavingRating, setIsSavingRating] = useState(false)
  const [ratingFeedback, setRatingFeedback] = useState(null)
  //recommendations keeps the list of movies while setrecommendation update it 
  const [ratingValue, setRatingValue] = useState('')
  const [isLoadingRating, setIsLoadingRating] = useState(false)
  const [ratingLoadError, setRatingLoadError] = useState('')
  const selectedMovieId = selectedMovie?.movie_id
  const [recommendations, setRecommendations] = useState(null)
  const [isLoading, setIsLoading] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')
  const [session, setSession] = useState(null)//keeps token and log account
  const [isRestoringSession, setIsRestoringSession] = useState(
    () => Boolean(sessionStorage.getItem('movieAccessToken')),
  )
  const [activePage, setActivePage] = useState('movies')
  const [loginError, setLoginError] = useState('')
  const [isLoggingIn, setIsLoggingIn] = useState(false)
  const [isRegistering, setIsRegistering] = useState(false)
  const [registerMessage, setRegisterMessage] = useState(null)
  const accessToken = session?.accessToken
  const activeRatingUserId = session ? String(session.user.user_id) : ''

  useEffect(() => {
    const token = sessionStorage.getItem('movieAccessToken')
    if (!token) return

    const controller = new AbortController()

    async function restoreSession() {
      try {
        const response = await fetch('/auth/me', {
          headers: { Authorization: `Bearer ${token}` },
          signal: controller.signal,
        })

        if (controller.signal.aborted) return

        if (response.status === 401) {
          sessionStorage.removeItem('movieAccessToken')
          return
        }

        if (response.ok) {
          const user = await response.json()
          if (!controller.signal.aborted) {
            setSession({ accessToken: token, user })
          }
        }
      } catch (error) {
        if (!controller.signal.aborted) {
          console.error('Could not restore session', error)
        }
      } finally {
        if (!controller.signal.aborted) {
          setIsRestoringSession(false)
        }
      }
    }

    restoreSession()
    return () => controller.abort()
  }, [])

async function handleSubmit(event) {
  //prevent the page of being refresh
  event.preventDefault()
  if (!session || isLoading || isLoggingIn) {
    return
  }

  const userId = session.user.user_id
  setRecommendations(null)
  setIsLoading(true)
  setErrorMessage('')
  
  
  //if (!response.ok)=eğer api 404 , 500 gibi hatalar verirse catch bölümüne atla
  try {
    const response = await fetch(`/users/${userId}/recommendations`, {
      headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
    })

    if (!response.ok) {
      throw new Error(`API error: ${response.status}`)
    }

    const movies = await response.json()
    setRecommendations(movies)

  } catch (error) {
    console.error('Could not load recommendations', error)
    setErrorMessage('Could not load recommendations. Please try again.')
  }finally {
    setIsLoading(false)
  } 
}

async function handleMovieSearch(event) {
  event.preventDefault()

  const formData = new FormData(event.currentTarget)
  const query = formData.get('movieQuery').trim()

  setMovieSearchResults(null)
  setMovieSearchError('')

  try {
    const response = await fetch(`/movies?q=${encodeURIComponent(query)}`)

    if (!response.ok) {
      throw new Error(`Movie search failed (${response.status})`)
    }

    const movies = await response.json()
    setMovieSearchResults(movies)
  } catch (error) {
    console.error(error)
    setMovieSearchError('Could not search for movies. Please try again.')
  }
}

useEffect(() => {
  setRatingValue('')
  setRatingLoadError('')

  if (!selectedMovieId || !/^[1-9]\d*$/.test(activeRatingUserId)) {
    setIsLoadingRating(false)
    return
  }

  const controller = new AbortController()
  setIsLoadingRating(true)

  async function loadRating() {
    try {
      const response = await fetch(
        `/users/${activeRatingUserId}/ratings/${selectedMovieId}`,
        {
          signal: controller.signal,
          headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
        },
      )

      if (!response.ok) {
        throw new Error(`Rating lookup failed (${response.status})`)
      }

      const { rating } = await response.json()
      if (!controller.signal.aborted) {
        setRatingValue(rating === null ? '' : String(Number(rating)))
      }
    } catch {
      if (!controller.signal.aborted) {
        setRatingLoadError('Could not load the saved rating.')
      }
    } finally {
      if (!controller.signal.aborted) {
        setIsLoadingRating(false)
      }
    }
  }

  loadRating()
  return () => controller.abort()
}, [activeRatingUserId, selectedMovieId, accessToken])

async function handleSaveRating(event) {
  event.preventDefault()

  if (isLoggingIn || isLoadingRating || isSavingRating) {
    return
  }

  const formData = new FormData(event.currentTarget)
  const userId = activeRatingUserId
  const authHeaders = accessToken ? { Authorization: `Bearer ${accessToken}` } : {}
  const rating = Number(formData.get('rating'))

  setIsSavingRating(true)
  setRatingFeedback(null)

  try {
    const response = await fetch(
      `/users/${userId}/ratings/${selectedMovie.movie_id}`,
      {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json', ...authHeaders },
        body: JSON.stringify({ rating }),
      },
    )

    if (!response.ok) {
      throw new Error(`Rating request failed (${response.status})`)
    }

    {/*refresh recomendation for user after rating a movie*/}
    const savedRating = await response.json()

    try {
      const refreshResponse = await fetch(
        `/users/${userId}/recommendations/refresh`,
        { method: 'POST', headers: authHeaders },
      )

      if (!refreshResponse.ok) {
        throw new Error(`Recommendation refresh failed (${refreshResponse.status})`)
      }

      setRatingFeedback({
        success: true,
        message: `Saved rating: ${savedRating.rating}/5. Recommendations updated.`,
      })
    } catch {
      setRatingFeedback({
        success: false,
        message: `Saved rating: ${savedRating.rating}/5, but recommendations could not be updated.`,
      })
    }
  } catch {
    setRatingFeedback({
      success: false,
      message: 'Could not save your rating. Please try again.',
    })
  } finally {
    setIsSavingRating(false)
  }
}

async function handleLogin(event) {
  event.preventDefault()

  if (isLoggingIn || isRegistering) {
    return
  }

  const formData = new FormData(event.currentTarget)
  const email = formData.get('email')
  const password = formData.get('password')

  setLoginError('')
  setIsLoggingIn(true)

  try {
    const loginResponse = await fetch('/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    })

    if (loginResponse.status === 401) {
      setLoginError('Invalid email or password.')
      return
    }

    if (!loginResponse.ok) {
      throw new Error('Login request failed')
    }

    const { access_token: accessToken } = await loginResponse.json()
    const profileResponse = await fetch('/auth/me', {
      headers: { Authorization: `Bearer ${accessToken}` },
    })

    if (!profileResponse.ok) {
      throw new Error('Profile request failed')
    }

    const user = await profileResponse.json()
    setRatingFeedback(null)
    setRecommendations(null)
    setErrorMessage('')
    setRegisterMessage(null)
    sessionStorage.setItem('movieAccessToken', accessToken)
    setSession({ accessToken, user })
  } catch {
    setLoginError('Could not sign in. Please try again.')
  } finally {
    setIsLoggingIn(false)
  }
}

async function handleRegister(event) {
  event.preventDefault()
  if (isRegistering || isLoggingIn) {
    return
  }

  const form = event.currentTarget
  const formData = new FormData(form)
  const email = formData.get('email')
  const password = formData.get('password')

  setRegisterMessage(null)
  setIsRegistering(true)

  try {
    const response = await fetch('/auth/register', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    })

    if (response.status === 409) {
      setRegisterMessage({ success: false, text: 'This email is already registered. Please sign in.' })
      return
    }

    if (!response.ok) {
      throw new Error('Registration request failed')
    }

    form.reset()
    setRegisterMessage({ success: true, text: 'Account created. You can now sign in.' })
  } catch {
    setRegisterMessage({ success: false, text: 'Could not create your account. Check your details and try again.' })
  } finally {
    setIsRegistering(false)
  }
}

  return (
    <main className="app-shell">
      <h1>Movie Recommendation System</h1>
      <p>Discover movies based on your rating history.</p>

      {isRestoringSession ? (
        <p role="status">Restoring session…</p>
      ) : (
      <section>
        {!session && <h2>Account</h2>}

        {session ? (
          <div className="account-bar">
            <p>Signed in as <strong>{session.user.email}</strong></p>
            <button
              type="button"
              disabled={isSavingRating || isLoading}
              onClick={() => {
                setRatingFeedback(null)
                setRecommendations(null)
                setErrorMessage('')
                setActivePage('movies')
                sessionStorage.removeItem('movieAccessToken')
                setSession(null)
              }}
            >
              Sign out
            </button>
          </div>
        ) : (
          <form className="form-panel" onSubmit={handleLogin}>
            <label htmlFor="login-email">Email</label>
            <input id="login-email" name="email" type="email" autoComplete="email" required />

            <label htmlFor="login-password">Password</label>
            <input
              id="login-password"
              name="password"
              type="password"
              autoComplete="current-password"
              required
            />

            <button type="submit" disabled={isLoggingIn || isSavingRating || isLoading || isRegistering}>
              {isLoggingIn ? 'Signing in…' : 'Sign in'}
            </button>

            {loginError && <p role="alert">{loginError}</p>}
          </form>
        )}
        {!session && (
          <form className="form-panel" onSubmit={handleRegister}>
            <h3>Create an account</h3>

            <label htmlFor="register-email">Email</label>
            <input id="register-email" name="email" type="email" autoComplete="email" required />

            <label htmlFor="register-password">Password</label>
            <input
              id="register-password"
              name="password"
              type="password"
              autoComplete="new-password"
              minLength={8}
              maxLength={128}
              required
            />

            <button type="submit" disabled={isRegistering || isLoggingIn}>
              {isRegistering ? 'Creating account…' : 'Create account'}
            </button>

            {registerMessage && (
              <p role={registerMessage.success ? 'status' : 'alert'}>{registerMessage.text}</p>
            )}
          </form>
        )}
      </section>
      )}

      {session && (
        <nav className="page-nav" aria-label="Account pages">
          <button
            type="button"
            aria-pressed={activePage === 'movies'}
            onClick={() => setActivePage('movies')}
          >
            Movies
          </button>
          <button
            type="button"
            aria-pressed={activePage === 'ratings'}
            onClick={() => setActivePage('ratings')}
          >
            My Ratings
          </button>
        </nav>
      )}

      {session && activePage === 'ratings' && (
        <MyRatings accessToken={accessToken} />
      )}

      {session && activePage === 'movies' && (
        <>
          <section className="content-panel">
            <h2>Find a movie</h2>

            <form className="form-panel" onSubmit={handleMovieSearch}>
              <label htmlFor="movie-query">Movie title</label>
              <input id="movie-query" name="movieQuery" type="search" required />
              <button type="submit">Search</button>
            </form>

            {movieSearchError && <p role="alert">{movieSearchError}</p>}

            {movieSearchResults?.length === 0 && <p>No matching movies found.</p>}

            {movieSearchResults?.length > 0 && (
              <ul className="search-results">
                {movieSearchResults.map((movie) => (
                  <li key={movie.movie_id}>
                    <button
                      type="button"
                      disabled={isSavingRating}
                      onClick={() => {
                        setSelectedMovie(movie)
                        setRatingFeedback(null)
                      }}
                    >
                      <MoviePoster tmdbId={movie.tmdb_id} />
                      <span>{movie.title}</span>
                    </button>
                  </li>
                ))}
              </ul>
            )}


            {selectedMovie && (
              <form className="form-panel" key={selectedMovie.movie_id} onSubmit={handleSaveRating}>
                <p>Selected movie: <strong>{selectedMovie.title}</strong></p>

                <label htmlFor="movie-rating">Your rating</label>
                <select
                  id="movie-rating"
                  name="rating"
                  value={ratingValue}
                  onChange={(event) => setRatingValue(event.target.value)}
                  disabled={isLoadingRating || isSavingRating}
                  required
                >

                  <option value="" disabled>Choose a rating</option>
                  {[0.5, 1, 1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5].map((rating) => (
                    <option key={rating} value={rating}>{rating}</option>
                  ))}
                </select>

                <button type="submit" disabled={isSavingRating}>
                  {isSavingRating ? 'Saving…' : 'Save rating'}
                </button>

                {isLoadingRating && <p role="status">Loading saved rating…</p>}
                {ratingLoadError && <p role="alert">{ratingLoadError}</p>}

                {ratingFeedback && (
                  <p role={ratingFeedback.success ? 'status' : 'alert'}>
                    {ratingFeedback.message}
                  </p>
                )}
              </form>
            )}

          </section>

          <section className="content-panel">
            <h2>Recommendations</h2>
            <form className="form-panel" onSubmit={handleSubmit}>
              <button type="submit" disabled={isLoading || isLoggingIn}>Get Recommendations</button>
            </form>

            {errorMessage && <p role="alert">{errorMessage}</p>}
            {isLoading && <p role="status">Loading recommendations…</p>}
            {recommendations?.length === 0 && (
              <p>No recommendations found for this user.</p>
            )}

            {recommendations?.length > 0 && (
              <ol className='recommendation-grid'>
                {recommendations.map((movie) => (
                  <li key={movie.movie_id} className="recommendation-item">
                    <MoviePoster key={movie.tmdb_id} tmdbId={movie.tmdb_id} />
                    <span className="recommendation-title">{movie.title}</span>
                    {movie.genres && movie.genres !== '(no genres listed)' && (
                      <span>{movie.genres.split('|').join(' · ')}</span>
                    )}
                    <span className="recommendation-score">
                      {Math.round(movie.like_probability * 100)}% match
                    </span>
                  </li>
                ))}
              </ol>
            )}
          </section>
        </>
      )}
      <footer className="site-credits">
        <h2>Credits</h2>
        <a href="https://www.themoviedb.org/">
          <img src="/tmdb-logo.svg" alt="The Movie Database" width="64" />
        </a>
        <p>This product uses the TMDB API but is not endorsed or certified by TMDB.</p>
      </footer>
    </main>
  )
}
