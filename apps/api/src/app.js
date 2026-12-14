import express from 'express'

const app = express()

app.get('/api/v1/health', (req, res) => {
    res.status(200).json({ ok: true })
})

export default app
