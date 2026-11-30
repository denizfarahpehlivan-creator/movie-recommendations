import './App.css'

export default function App() {
  return (
    <main>
      <h1>Movie Recommendation System</h1>
      <p>Discover movies based on your rating history.</p>

      <label htmlFor="user-id">MovieLens User ID</label>
      <input
        id="user-id"
        type="number"
        min="1"
        placeholder="e.g. 1"
      />
    </main>
  )
}