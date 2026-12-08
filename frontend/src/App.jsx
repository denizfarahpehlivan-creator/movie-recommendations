import './App.css'
//usestate keep states update it and render it
import { useState } from 'react'

export default function App() {

  const [movieSearchResults, setMovieSearchResults] = useState(null)
  const [movieSearchError, setMovieSearchError] = useState('')
  const [selectedMovie, setSelectedMovie] = useState(null)
  //recommendations keeps the list of movies while setrecommendation update it 
  const [recommendations, setRecommendations] = useState(null)
  const [isLoading, setIsLoading] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')
async function handleSubmit(event) {
  //prevent the page of being refresh
  event.preventDefault()
  const formData = new FormData(event.currentTarget)
  const userId = formData.get('userId')
  setRecommendations(null)
  setIsLoading(true)
  setErrorMessage('')
  
  
  //if (!response.ok)=eğer api 404 , 500 gibi hatalar verirse catch bölümüne atla
  try {
    const response = await fetch(`/users/${userId}/recommendations`)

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

  return (
    <main>
      <h1>Movie Recommendation System</h1>
      <p>Discover movies based on your rating history.</p>

      <form className="recommendation-form" onSubmit={handleSubmit}>
        <label htmlFor="user-id">MovieLens User ID</label>
        <input
          id="user-id"
          name="userId"
          type="number"
          min="1"
          placeholder="e.g. 1"
          required
        />
        <button type="submit"  disabled={isLoading}>Get Recommendations</button>
      </form>

      {errorMessage && <p role="alert">{errorMessage}</p>}
      {isLoading && <p role="status">Loading recommendations…</p>}
      {recommendations?.length === 0 && (
        <p>No recommendations found for this user.</p>
      )}

      {recommendations?.length > 0 && (
        <ol>
          {recommendations.map((movie) => (
            <li key={movie.movie_id} className="recommendation-item">
              <span className="recommendation-title">{movie.title}</span>
              <span className="recommendation-score">
                {Math.round(movie.like_probability * 100)}% match
              </span>
            </li>
          ))}
        </ol>
      )}
      <section>
        <h2>Find a movie</h2>

        <form onSubmit={handleMovieSearch}>
          <label htmlFor="movie-query">Movie title</label>
          <input id="movie-query" name="movieQuery" type="search" required />
          <button type="submit">Search</button>
        </form>

        {movieSearchError && <p role="alert">{movieSearchError}</p>}

        {movieSearchResults?.length === 0 && <p>No matching movies found.</p>}

        {movieSearchResults?.length > 0 && (
          <ul>
            {movieSearchResults.map((movie) => (
              <li key={movie.movie_id}>
                <button type="button" onClick={() => setSelectedMovie(movie)}>
                  {movie.title}
                </button>
              </li>
            ))}
          </ul>
        )}

        
        {selectedMovie && (
          <div key={selectedMovie.movie_id}>
            <p>Selected movie: <strong>{selectedMovie.title}</strong></p>

            <label htmlFor="movie-rating">Your rating</label>
            <select id="movie-rating" name="rating" defaultValue="">
              <option value="" disabled>Choose a rating</option>
              {[0.5, 1, 1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5].map((rating) => (
                <option key={rating} value={rating}>{rating}</option>
              ))}
            </select>
          </div>
        )}
        
      </section>
    </main>
  )
}