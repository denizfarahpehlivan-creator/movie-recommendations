import './App.css'

export default function App() {
async function handleSubmit(event) {
  //prevent the page of being refresh
  event.preventDefault()
  const formData = new FormData(event.currentTarget)
  const userId = formData.get('userId')
  
  //if (!response.ok)=eğer api 404 , 500 gibi hatalar verirse catch bölümüne atla
  try {
    const response = await fetch(`/users/${userId}/recommendations`)

    if (!response.ok) {
      throw new Error(`API error: ${response.status}`)
    }

    const recommendations = await response.json()
    console.log('Recommendations', recommendations)
  } catch (error) {
    console.error('Could not load recommendations', error)
  }
}
  return (
    <main>
      <h1>Movie Recommendation System</h1>
      <p>Discover movies based on your rating history.</p>

      <form onSubmit={handleSubmit}>
        <label htmlFor="user-id">MovieLens User ID</label>
        <input
          id="user-id"
          name="userId"
          type="number"
          min="1"
          placeholder="e.g. 1"
          required
        />
        <button type="submit">Get Recommendations</button>
      </form>
    </main>
  )
}