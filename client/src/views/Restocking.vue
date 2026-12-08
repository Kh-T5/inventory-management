<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else>
      <div class="card budget-card">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.budget') }}</h3>
          <span class="budget-value">{{ formatMoney(budget) }}</span>
        </div>
        <input
          v-model.number="budget"
          class="budget-slider"
          type="range"
          min="0"
          :max="maxBudget"
          step="100"
          :aria-label="t('restocking.budget')"
        />
        <div class="slider-scale">
          <span>{{ formatMoney(0) }}</span>
          <span>{{ formatMoney(maxBudget) }}</span>
        </div>
      </div>

      <div class="stats-grid">
        <div class="stat-card info">
          <div class="stat-label">{{ t('restocking.budget') }}</div>
          <div class="stat-value">{{ formatMoney(budget) }}</div>
        </div>
        <div class="stat-card success">
          <div class="stat-label">{{ t('restocking.recommendedTotal') }}</div>
          <div class="stat-value">{{ formatMoney(recommendedTotal) }}</div>
        </div>
        <div class="stat-card warning">
          <div class="stat-label">{{ t('restocking.remaining') }}</div>
          <div class="stat-value">{{ formatMoney(budget - recommendedTotal) }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.itemsToRestock') }}</div>
          <div class="stat-value">{{ recommendations.length }}</div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.recommendations') }}</h3>
          <button
            class="place-order-btn"
            :disabled="recommendations.length === 0 || submitting"
            @click="placeOrder"
          >
            {{ submitting ? t('restocking.placing') : t('restocking.placeOrder') }}
          </button>
        </div>

        <div v-if="submittedOrder" class="notice success-notice">
          {{ t('restocking.orderPlaced', {
            number: submittedOrder.order_number,
            date: formatDate(submittedOrder.expected_delivery),
            days: submittedOrder.lead_time_days
          }) }}
          <router-link to="/orders">{{ t('restocking.viewOrders') }}</router-link>
        </div>
        <div v-if="submitError" class="notice error-notice">{{ submitError }}</div>

        <div v-if="recommendations.length === 0" class="empty">{{ t('restocking.noRecommendations') }}</div>
        <div v-else class="table-container">
          <table>
            <thead>
              <tr>
                <th>{{ t('restocking.table.sku') }}</th>
                <th>{{ t('restocking.table.item') }}</th>
                <th>{{ t('restocking.table.trend') }}</th>
                <th>{{ t('restocking.table.current') }}</th>
                <th>{{ t('restocking.table.forecast') }}</th>
                <th>{{ t('restocking.table.quantity') }}</th>
                <th>{{ t('restocking.table.unitCost') }}</th>
                <th>{{ t('restocking.table.lineTotal') }}</th>
                <th>{{ t('restocking.table.leadTime') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="rec in recommendations" :key="rec.item_sku">
                <td><strong>{{ rec.item_sku }}</strong></td>
                <td>{{ translateProductName(rec.item_name) }}</td>
                <td><span :class="['badge', rec.trend]">{{ t(`trends.${rec.trend}`) }}</span></td>
                <td>{{ rec.current_demand }}</td>
                <td>{{ rec.forecasted_demand }}</td>
                <td>
                  <strong>{{ rec.quantity }}</strong>
                  <span v-if="rec.quantity < rec.need" class="partial">/ {{ rec.need }}</span>
                </td>
                <td>{{ formatMoney(rec.unit_cost, 2) }}</td>
                <td><strong>{{ formatMoney(rec.line_total, 2) }}</strong></td>
                <td>{{ t('restocking.days', { count: rec.lead_time_days }) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, onMounted } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'

const TREND_PRIORITY = { increasing: 0, stable: 1, decreasing: 2 }

/**
 * Greedy budget allocation. Items are ranked by trend (increasing first),
 * then by the cost of covering their full demand gap (largest first), and
 * each takes as many whole units as the remaining budget allows. A later,
 * cheaper item can still be funded after a pricier one is only partly filled.
 */
export function recommendRestock(forecasts, budget) {
  const candidates = forecasts
    .map(f => ({ ...f, need: Math.max(f.forecasted_demand - f.current_demand, 0) }))
    .filter(f => f.need > 0 && f.unit_cost > 0)
    .sort((a, b) =>
      (TREND_PRIORITY[a.trend] ?? 3) - (TREND_PRIORITY[b.trend] ?? 3) ||
      b.need * b.unit_cost - a.need * a.unit_cost
    )

  let remaining = budget
  const result = []
  for (const item of candidates) {
    const quantity = Math.min(item.need, Math.floor(remaining / item.unit_cost))
    if (quantity <= 0) continue
    const lineTotal = Math.round(quantity * item.unit_cost * 100) / 100
    remaining -= lineTotal
    result.push({ ...item, quantity, line_total: lineTotal })
  }
  return result
}

export default {
  name: 'Restocking',
  setup() {
    const { t, currentLocale, currentCurrency, translateProductName } = useI18n()

    const loading = ref(true)
    const error = ref(null)
    const forecasts = ref([])
    const budget = ref(0)
    const submitting = ref(false)
    const submittedOrder = ref(null)
    const submitError = ref(null)

    // Slider tops out at the cost of covering every demand gap, rounded up to $100
    const maxBudget = computed(() => {
      const full = recommendRestock(forecasts.value, Infinity)
        .reduce((sum, r) => sum + r.line_total, 0)
      return Math.max(Math.ceil(full / 100) * 100, 100)
    })

    const recommendations = computed(() => recommendRestock(forecasts.value, budget.value))

    const recommendedTotal = computed(() =>
      Math.round(recommendations.value.reduce((sum, r) => sum + r.line_total, 0) * 100) / 100
    )

    const formatMoney = (value, digits = 0) => {
      const symbol = currentCurrency.value === 'JPY' ? '¥' : '$'
      return symbol + Number(value).toLocaleString(undefined, {
        minimumFractionDigits: digits,
        maximumFractionDigits: digits
      })
    }

    const formatDate = (dateString) => {
      const locale = currentLocale.value === 'ja' ? 'ja-JP' : 'en-US'
      return new Date(dateString).toLocaleDateString(locale, { year: 'numeric', month: 'short', day: 'numeric' })
    }

    const loadForecasts = async () => {
      try {
        loading.value = true
        forecasts.value = await api.getDemandForecasts()
        budget.value = Math.round(maxBudget.value / 2 / 100) * 100
      } catch (err) {
        error.value = t('restocking.loadError') + ': ' + err.message
      } finally {
        loading.value = false
      }
    }

    const placeOrder = async () => {
      submitting.value = true
      submitError.value = null
      submittedOrder.value = null
      try {
        submittedOrder.value = await api.createRestockOrder({
          budget: budget.value,
          items: recommendations.value.map(r => ({ item_sku: r.item_sku, quantity: r.quantity }))
        })
      } catch (err) {
        submitError.value = t('restocking.submitError') + ': ' + (err.response?.data?.detail || err.message)
      } finally {
        submitting.value = false
      }
    }

    onMounted(loadForecasts)

    return {
      t,
      loading,
      error,
      budget,
      maxBudget,
      recommendations,
      recommendedTotal,
      submitting,
      submittedOrder,
      submitError,
      placeOrder,
      formatMoney,
      formatDate,
      translateProductName
    }
  }
}
</script>

<style scoped>
.budget-card {
  margin-bottom: 1.5rem;
}

.budget-value {
  font-size: 1.5rem;
  font-weight: 700;
  color: #0f172a;
}

.budget-slider {
  width: 100%;
  accent-color: #0f172a;
  cursor: pointer;
}

.slider-scale {
  display: flex;
  justify-content: space-between;
  font-size: 0.813rem;
  color: #64748b;
  margin-top: 0.25rem;
}

.place-order-btn {
  background: #0f172a;
  color: white;
  border: none;
  border-radius: 6px;
  padding: 0.5rem 1.25rem;
  font-weight: 600;
  cursor: pointer;
}

.place-order-btn:disabled {
  background: #94a3b8;
  cursor: not-allowed;
}

.notice {
  padding: 0.75rem 1rem;
  border-radius: 6px;
  margin-bottom: 1rem;
  font-size: 0.875rem;
}

.notice a {
  margin-left: 0.5rem;
  font-weight: 600;
  color: inherit;
}

.success-notice {
  background: #dcfce7;
  color: #166534;
}

.error-notice {
  background: #fee2e2;
  color: #991b1b;
}

.partial {
  color: #64748b;
  font-size: 0.813rem;
  margin-left: 0.25rem;
}

.empty {
  color: #64748b;
  padding: 1rem 0;
}
</style>
