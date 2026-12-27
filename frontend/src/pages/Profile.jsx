import { useEffect, useState } from 'react'
import { profileApi } from '../services/api'

const ALLERGEN_OPTIONS = ['peanut', 'dairy', 'gluten', 'soy', 'sesame']
const NO_DEFAULT_ADDRESS_MESSAGE = 'No default delivery address is saved.'

function emptyAddressForm() {
  return { address: '', city: '', latitude: '', longitude: '' }
}

function profileForm(profile) {
  return {
    name: profile.name,
    diet: profile.diet,
    allergens: profile.allergens,
    default_budget: profile.default_budget,
  }
}

function addressForm(address) {
  return {
    address: address.address,
    city: address.city,
    latitude: String(address.latitude),
    longitude: String(address.longitude),
  }
}

export default function Profile() {
  const [profile, setProfile] = useState(null)
  const [form, setForm] = useState(null)
  const [deliveryAddress, setDeliveryAddress] = useState(emptyAddressForm)
  const [loading, setLoading] = useState(true)
  const [addressLoading, setAddressLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [addressSaving, setAddressSaving] = useState(false)
  const [locationLoading, setLocationLoading] = useState(false)
  const [hasDefaultAddress, setHasDefaultAddress] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [addressError, setAddressError] = useState('')
  const [addressSuccess, setAddressSuccess] = useState('')
  const [locationError, setLocationError] = useState('')
  const [locationMessage, setLocationMessage] = useState('')

  useEffect(() => {
    let active = true

    async function loadProfile() {
      try {
        const loadedProfile = await profileApi.get()
        if (active) {
          setProfile(loadedProfile)
          setForm(profileForm(loadedProfile))
        }
      } catch (requestError) {
        if (active) setError(requestError.message)
      } finally {
        if (active) setLoading(false)
      }
    }

    async function loadDefaultAddress() {
      try {
        const loadedAddress = await profileApi.getDefaultAddress()
        if (active) {
          setDeliveryAddress(addressForm(loadedAddress))
          setHasDefaultAddress(true)
        }
      } catch (requestError) {
        if (active && requestError.message === NO_DEFAULT_ADDRESS_MESSAGE) {
          setDeliveryAddress(emptyAddressForm())
          setHasDefaultAddress(false)
        } else if (active) {
          setAddressError(requestError.message)
        }
      } finally {
        if (active) setAddressLoading(false)
      }
    }

    loadProfile()
    loadDefaultAddress()
    return () => {
      active = false
    }
  }, [])

  function updateField(event) {
    const { name, value } = event.target
    setForm((current) => ({ ...current, [name]: value }))
  }

  function toggleAllergen(allergen) {
    setForm((current) => ({
      ...current,
      allergens: current.allergens.includes(allergen)
        ? current.allergens.filter((value) => value !== allergen)
        : [...current.allergens, allergen],
    }))
  }

  function updateAddressField(event) {
    const { name, value } = event.target
    setDeliveryAddress((current) => ({ ...current, [name]: value }))
    setAddressError('')
    setAddressSuccess('')
  }

  function useCurrentLocation() {
    setLocationError('')
    setLocationMessage('')
    setAddressSuccess('')

    if (!navigator.geolocation) {
      setLocationError('Location is not available in this browser. Enter coordinates manually.')
      return
    }

    setLocationLoading(true)
    try {
      navigator.geolocation.getCurrentPosition(
        (position) => {
          setDeliveryAddress((current) => ({
            ...current,
            latitude: position.coords.latitude.toFixed(6),
            longitude: position.coords.longitude.toFixed(6),
          }))
          setLocationMessage('Coordinates filled in. Your address and city were not changed.')
          setLocationLoading(false)
        },
        (locationRequestError) => {
          const messages = {
            1: 'Location permission was denied. Allow location access or enter coordinates manually.',
            2: 'Your location could not be determined. Try again or enter coordinates manually.',
            3: 'The location request timed out. Try again or enter coordinates manually.',
          }
          setLocationError(messages[locationRequestError.code] || 'Unable to get your current location. Enter coordinates manually.')
          setLocationLoading(false)
        },
        { enableHighAccuracy: true, timeout: 12000, maximumAge: 0 },
      )
    } catch (locationRequestError) {
      setLocationError(locationRequestError.message || 'Unable to get your current location. Enter coordinates manually.')
      setLocationLoading(false)
    }
  }

  async function saveAddress(event) {
    event.preventDefault()
    setAddressError('')
    setAddressSuccess('')
    setLocationError('')
    setLocationMessage('')

    if (!deliveryAddress.address.trim() || !deliveryAddress.city.trim()
      || deliveryAddress.latitude === '' || deliveryAddress.longitude === '') {
      setAddressError('Enter the address, city, latitude, and longitude before saving.')
      return
    }

    setAddressSaving(true)
    try {
      const savedAddress = await profileApi.saveDefaultAddress({
        address: deliveryAddress.address.trim(),
        city: deliveryAddress.city.trim(),
        latitude: Number(deliveryAddress.latitude),
        longitude: Number(deliveryAddress.longitude),
      })
      setDeliveryAddress(addressForm(savedAddress))
      setHasDefaultAddress(true)
      setAddressSuccess('Your default delivery address has been saved.')
    } catch (requestError) {
      setAddressError(requestError.message)
    } finally {
      setAddressSaving(false)
    }
  }

  async function saveProfile(event) {
    event.preventDefault()
    setSaving(true)
    setError('')
    setSuccess('')

    try {
      const updatedProfile = await profileApi.update({
        name: form.name.trim(),
        diet: form.diet,
        allergens: form.allergens,
        default_budget: Number(form.default_budget),
      })
      setProfile(updatedProfile)
      setForm(profileForm(updatedProfile))
      setSuccess('Your profile has been saved.')
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setSaving(false)
    }
  }

  if (loading) {
    return <section className="profile-card"><div className="loading-state"><span className="spinner" />Loading profile...</div></section>
  }

  if (!form || !profile) {
    return (
      <section className="profile-card">
        <h1>Profile</h1>
        {error && <div className="inline-error" role="alert">{error}</div>}
      </section>
    )
  }

  const allergenOptions = [...new Set([...ALLERGEN_OPTIONS, ...form.allergens])]

  return (
    <section className="profile-card">
      <h1>Profile</h1>
      <p className="profile-description">Manage your account details and food preferences.</p>
      {error && <div className="inline-error" role="alert">{error}</div>}
      {success && <div className="inline-success" role="status">{success}</div>}
      <form className="auth-form" onSubmit={saveProfile}>
        <label>Name
          <input
            name="name"
            value={form.name}
            minLength="2"
            maxLength="100"
            required
            onChange={updateField}
          />
        </label>
        <label>Email
          <input type="email" value={profile.email} readOnly />
        </label>
        <div className="form-row">
          <label>Diet
            <select name="diet" value={form.diet} onChange={updateField}>
              <option value="veg">Vegetarian</option>
              <option value="nonveg">Non-vegetarian</option>
              <option value="eggetarian">Eggetarian</option>
              <option value="jain">Jain</option>
            </select>
          </label>
          <label>Default budget
            <input
              name="default_budget"
              type="number"
              min="1"
              step="1"
              value={form.default_budget}
              required
              onChange={updateField}
            />
          </label>
        </div>
        <fieldset>
          <legend>Allergens to avoid</legend>
          <div className="allergen-options">
            {allergenOptions.map((allergen) => (
              <label key={allergen}>
                <input
                  type="checkbox"
                  checked={form.allergens.includes(allergen)}
                  onChange={() => toggleAllergen(allergen)}
                />
                {allergen}
              </label>
            ))}
          </div>
        </fieldset>
        <button className="primary-button full" disabled={saving}>
          {saving ? 'Saving...' : 'Save changes'}
        </button>
      </form>
      <section className="delivery-address-section" aria-labelledby="delivery-address-title">
        <h2 id="delivery-address-title">Delivery Address</h2>
        <p className="profile-description">This default address is used when calculating delivery details at checkout.</p>
        {addressLoading ? (
          <div className="loading-state"><span className="spinner" />Loading delivery address...</div>
        ) : (
          <>
            {!hasDefaultAddress && !addressError && (
              <p className="address-note">No default delivery address saved yet.</p>
            )}
            {addressError && <div className="inline-error" role="alert">{addressError}</div>}
            {addressSuccess && <div className="inline-success" role="status">{addressSuccess}</div>}
            {locationMessage && <div className="inline-success" role="status">{locationMessage}</div>}
            {locationError && <div className="inline-error" role="alert">{locationError}</div>}
            <form className="auth-form address-form" onSubmit={saveAddress}>
              <label>Full address
                <input
                  name="address"
                  value={deliveryAddress.address}
                  required
                  onChange={updateAddressField}
                />
              </label>
              <label>City
                <input
                  name="city"
                  value={deliveryAddress.city}
                  maxLength="100"
                  required
                  onChange={updateAddressField}
                />
              </label>
              <div className="form-row">
                <label>Latitude
                  <input
                    name="latitude"
                    type="number"
                    min="-90"
                    max="90"
                    step="any"
                    value={deliveryAddress.latitude}
                    required
                    onChange={updateAddressField}
                  />
                </label>
                <label>Longitude
                  <input
                    name="longitude"
                    type="number"
                    min="-180"
                    max="180"
                    step="any"
                    value={deliveryAddress.longitude}
                    required
                    onChange={updateAddressField}
                  />
                </label>
              </div>
              <button
                type="button"
                className="secondary-button"
                disabled={locationLoading || addressLoading}
                onClick={useCurrentLocation}
              >
                {locationLoading ? 'Getting location...' : 'Use My Current Location'}
              </button>
              <button className="primary-button full" disabled={addressSaving || addressLoading}>
                {addressSaving ? 'Saving address...' : 'Save default address'}
              </button>
            </form>
          </>
        )}
      </section>
    </section>
  )
}
