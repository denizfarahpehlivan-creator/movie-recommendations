import { useEffect, useState } from 'react'

export default function MoviePoster({ tmdbId }) {
  const [posterUrl, setPosterUrl] = useState(null)

  useEffect(() => {
    if (tmdbId == null) return

    const controller = new AbortController()

    async function loadPoster() {
      try {
        const response = await fetch(`/movies/tmdb/${tmdbId}/poster`, {
          signal: controller.signal,
        })

        if (!response.ok) return

        const { poster_url } = await response.json()
        if (!controller.signal.aborted) {
          setPosterUrl(poster_url)
        }
      } catch {
        // Keep the placeholder when the request fail
      }
    }

    loadPoster()
    return () => controller.abort()
  }, [tmdbId])

  if (!posterUrl) {
    return <div className="movie-poster movie-poster-placeholder">No poster</div>
  }

  return (
    <img
      className="movie-poster"
      src={posterUrl}
      alt=""
      loading="lazy"
      onError={() => setPosterUrl(null)}
    />
  )
}