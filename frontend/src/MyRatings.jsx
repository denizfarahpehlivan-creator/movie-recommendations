import { useEffect, useState } from 'react'
import MoviePoster from './MoviePoster'

export default function MyRatings({ accessToken }) {
  const [ratings, setRatings] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    const controller = new AbortController()

    async function loadRatings() {
      try {
        const response = await fetch('/users/me/ratings', {
          headers: { Authorization: `Bearer ${accessToken}` },
          signal: controller.signal,
        })

        if (!response.ok) {
          throw new Error(`API error: ${response.status}`)
        }

        setRatings(await response.json())
      } catch {
        if (!controller.signal.aborted) {
          setError('Could not load your ratings.')
        }
      }
    }

    loadRatings()
    return () => controller.abort()
  }, [accessToken])

  return (
    <section className="content-panel">
      <h2>My Ratings</h2>

      {error && <p role="alert">{error}</p>}
      {!error && ratings === null && <p role="status">Loading ratings…</p>}
      {ratings?.length === 0 && <p>You haven’t rated any movies yet.</p>}

      {ratings?.length > 0 && (
        <ul className="recommendation-grid ratings-grid">
          {ratings.map(({ movie_id, title, rating, rated_at, tmdb_id, genres }) => (
            <li key={movie_id} className="recommendation-item">
              <MoviePoster tmdbId={tmdb_id} />
              <strong>
                {title.replace(/^(.+), (The|A|An)( \(\d{4}\))?$/, '$2 $1$3')}
              </strong>
              
              {genres && genres !== '(no genres listed)' && (
                <span>{genres.split('|').join(' · ')}</span>
              )}

              <div className="rating-details">
                <span className="rating-score">{rating}/5</span>
                <time dateTime={rated_at}>
                    {new Date(rated_at).toLocaleDateString('en-GB', {
                    day: 'numeric',
                    month: 'short',
                    year: 'numeric',
                    })}
                </time>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}