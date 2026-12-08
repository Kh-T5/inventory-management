<template>
  <div class="reports">
    <div class="page-header">
      <h2>{{ t('reports.title') }}</h2>
      <p>{{ t('reports.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('reports.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else-if="!hasData" class="loading">{{ t('reports.noData') }}</div>
    <div v-else>
      <!-- Quarterly Performance -->
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('reports.quarterly.title') }}</h3>
        </div>
        <div class="table-container">
          <table class="reports-table">
            <thead>
              <tr>
                <th>{{ t('reports.quarterly.quarter') }}</th>
                <th>{{ t('reports.quarterly.totalOrders') }}</th>
                <th>{{ t('reports.quarterly.totalRevenue') }}</th>
                <th>{{ t('reports.quarterly.avgOrderValue') }}</th>
                <th>{{ t('reports.quarterly.fulfillmentRate') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in quarterRows" :key="row.key">
                <td><strong>{{ row.label }}</strong></td>
                <td>{{ row.totalOrders }}</td>
                <td>{{ row.revenue }}</td>
                <td>{{ row.avgOrderValue }}</td>
                <td>
                  <span :class="row.fulfillmentClass">
                    {{ row.fulfillmentRate }}%
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- Monthly Trends Chart -->
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('reports.trend.title') }}</h3>
        </div>
        <div class="chart-container">
          <div class="bar-chart">
            <div v-for="row in monthRows" :key="row.key" class="bar-wrapper">
              <div class="bar-container">
                <div
                  class="bar"
                  :style="{ height: row.barHeight + 'px' }"
                  :title="row.revenueLabel"
                ></div>
              </div>
              <div class="bar-label">{{ row.label }}</div>
            </div>
          </div>
        </div>
      </div>

      <!-- Month-over-Month Comparison -->
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('reports.mom.title') }}</h3>
        </div>
        <div class="table-container">
          <table class="reports-table">
            <thead>
              <tr>
                <th>{{ t('reports.mom.month') }}</th>
                <th>{{ t('reports.mom.orders') }}</th>
                <th>{{ t('reports.mom.revenue') }}</th>
                <th>{{ t('reports.mom.change') }}</th>
                <th>{{ t('reports.mom.growthRate') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in monthRows" :key="row.key">
                <td><strong>{{ row.label }}</strong></td>
                <td>{{ row.orders }}</td>
                <td>{{ row.revenueLabel }}</td>
                <td>
                  <span :class="row.changeClass">{{ row.changeText }}</span>
                </td>
                <td>
                  <span :class="row.changeClass">{{ row.growthText }}</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- Summary Stats -->
      <div class="stats-grid">
        <div class="stat-card">
          <div class="stat-label">{{ t('reports.summary.totalRevenue') }}</div>
          <div class="stat-value">{{ summary.totalRevenue }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('reports.summary.avgMonthlyRevenue') }}</div>
          <div class="stat-value">{{ summary.avgMonthlyRevenue }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('reports.summary.totalOrders') }}</div>
          <div class="stat-value">{{ summary.totalOrders }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('reports.summary.bestQuarter') }}</div>
          <div class="stat-value">{{ summary.bestQuarter }}</div>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, watch, onMounted } from 'vue'
import { api } from '../api'
import { useFilters } from '../composables/useFilters'
import { useI18n } from '../composables/useI18n'
import { formatCurrency } from '../utils/currency'

const MONTH_KEYS = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec']

export default {
  name: 'Reports',
  setup() {
    const { t, currentCurrency } = useI18n()
    const loading = ref(true)
    const error = ref(null)
    const quarterlyData = ref([])
    const monthlyData = ref([])

    // Shared global filters (same ones used by Dashboard, Orders and Backlog)
    const {
      selectedPeriod,
      selectedLocation,
      selectedCategory,
      selectedStatus,
      getCurrentFilters
    } = useFilters()

    // Incremented per request so a slow, superseded response cannot overwrite newer data
    let latestRequestId = 0

    const loadReports = async () => {
      const requestId = ++latestRequestId
      try {
        loading.value = true
        error.value = null
        const filters = getCurrentFilters()
        const [quarterly, monthly] = await Promise.all([
          api.getQuarterlyReports(filters),
          api.getMonthlyTrends(filters)
        ])
        if (requestId !== latestRequestId) return
        quarterlyData.value = quarterly
        monthlyData.value = monthly
      } catch (err) {
        if (requestId !== latestRequestId) return
        error.value = t('reports.loadError') + ': ' + err.message
      } finally {
        if (requestId === latestRequestId) loading.value = false
      }
    }

    // Reload whenever any global filter changes
    watch([selectedPeriod, selectedLocation, selectedCategory, selectedStatus], () => {
      loadReports()
    })

    onMounted(loadReports)

    const hasData = computed(() => quarterlyData.value.length > 0 || monthlyData.value.length > 0)

    const money = (amount) => formatCurrency(Number(amount) || 0, currentCurrency.value)

    // Quarter ids come from the API as "Q1-2025"; anything else is shown unchanged
    const formatQuarter = (quarterId) => {
      const match = /^Q([1-4])-(\d{4})$/.exec(quarterId || '')
      if (!match) return quarterId || '-'
      return t('reports.quarterLabel', { quarter: match[1], year: match[2] })
    }

    // Month ids come from the API as "YYYY-MM"; validate before parsing
    const formatMonth = (monthId) => {
      const match = /^(\d{4})-(\d{2})$/.exec(monthId || '')
      if (!match) return monthId || '-'
      const index = Number(match[2]) - 1
      if (index < 0 || index > 11) return monthId
      return t('reports.monthLabel', { month: t('months.' + MONTH_KEYS[index]), year: match[1] })
    }

    const getFulfillmentClass = (rate) => {
      if (rate >= 90) return 'badge success'
      if (rate >= 75) return 'badge warning'
      return 'badge danger'
    }

    const maxRevenue = computed(() => {
      return monthlyData.value.reduce((max, m) => Math.max(max, Number(m.revenue) || 0), 0)
    })

    // Bar height in px, max 200px for the highest month
    const getBarHeight = (revenue) => {
      if (maxRevenue.value === 0) return 0
      return ((Number(revenue) || 0) / maxRevenue.value) * 200
    }

    const quarterRows = computed(() => quarterlyData.value.map(q => ({
      key: q.quarter,
      label: formatQuarter(q.quarter),
      totalOrders: q.total_orders,
      revenue: money(q.total_revenue),
      avgOrderValue: money(q.avg_order_value),
      fulfillmentRate: q.fulfillment_rate ?? 0,
      fulfillmentClass: getFulfillmentClass(q.fulfillment_rate ?? 0)
    })))

    const monthRows = computed(() => monthlyData.value.map((month, index) => {
      const revenue = Number(month.revenue) || 0
      const hasPrevious = index > 0
      const previousRevenue = hasPrevious ? (Number(monthlyData.value[index - 1].revenue) || 0) : 0
      const diff = revenue - previousRevenue

      let changeText = '-'
      let growthText = '-'
      let changeClass = ''

      if (hasPrevious) {
        if (diff > 0) {
          changeText = '+' + money(diff)
          changeClass = 'positive-change'
        } else if (diff < 0) {
          changeText = '-' + money(Math.abs(diff))
          changeClass = 'negative-change'
        } else {
          changeText = money(0)
        }

        if (previousRevenue === 0) {
          growthText = t('reports.mom.na')
        } else {
          const rate = (diff / previousRevenue) * 100
          growthText = (rate > 0 ? '+' : '') + rate.toFixed(1) + '%'
        }
      }

      return {
        key: month.month,
        label: formatMonth(month.month),
        orders: month.order_count,
        revenue,
        revenueLabel: money(revenue),
        barHeight: getBarHeight(revenue),
        changeText,
        growthText,
        changeClass
      }
    }))

    const summary = computed(() => {
      const totalRevenue = monthlyData.value.reduce((sum, m) => sum + (Number(m.revenue) || 0), 0)
      const totalOrders = monthlyData.value.reduce((sum, m) => sum + (Number(m.order_count) || 0), 0)
      const count = monthlyData.value.length
      const best = quarterlyData.value.reduce((top, q) => {
        if (!top || (Number(q.total_revenue) || 0) > (Number(top.total_revenue) || 0)) return q
        return top
      }, null)

      return {
        totalRevenue: money(totalRevenue),
        avgMonthlyRevenue: money(count > 0 ? totalRevenue / count : 0),
        totalOrders,
        bestQuarter: best ? formatQuarter(best.quarter) : '-'
      }
    })

    return {
      t,
      loading,
      error,
      hasData,
      quarterRows,
      monthRows,
      summary
    }
  }
}
</script>

<style scoped>
.reports {
  padding: 0;
}

.card {
  background: white;
  border-radius: 12px;
  padding: 1.5rem;
  margin-bottom: 1.5rem;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
}

.card-header {
  margin-bottom: 1.5rem;
}

.card-title {
  font-size: 1.25rem;
  font-weight: 600;
  color: #0f172a;
  margin: 0;
}

.reports-table {
  width: 100%;
  border-collapse: collapse;
}

.reports-table th {
  background: #f8fafc;
  padding: 0.75rem;
  text-align: left;
  font-weight: 600;
  color: #64748b;
  border-bottom: 2px solid #e2e8f0;
}

.reports-table td {
  padding: 0.75rem;
  border-bottom: 1px solid #e2e8f0;
}

.reports-table tr:hover {
  background: #f8fafc;
}

.chart-container {
  padding: 2rem 1rem;
  min-height: 300px;
}

.bar-chart {
  display: flex;
  align-items: flex-end;
  justify-content: space-around;
  height: 250px;
  gap: 0.5rem;
}

.bar-wrapper {
  display: flex;
  flex-direction: column;
  align-items: center;
  flex: 1;
  max-width: 80px;
}

.bar-container {
  height: 200px;
  display: flex;
  align-items: flex-end;
  width: 100%;
}

.bar {
  width: 100%;
  background: linear-gradient(to top, #3b82f6, #60a5fa);
  border-radius: 4px 4px 0 0;
  transition: all 0.3s;
  cursor: pointer;
}

.bar:hover {
  background: linear-gradient(to top, #2563eb, #3b82f6);
}

.bar-label {
  font-size: 0.75rem;
  color: #64748b;
  text-align: center;
  transform: rotate(-45deg);
  white-space: nowrap;
  margin-top: 1.5rem;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
  gap: 1rem;
  margin-top: 1.5rem;
}

.stat-card {
  background: white;
  border-radius: 12px;
  padding: 1.5rem;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
  border-left: 4px solid #3b82f6;
}

.stat-label {
  font-size: 0.875rem;
  color: #64748b;
  margin-bottom: 0.5rem;
}

.stat-value {
  font-size: 1.875rem;
  font-weight: 700;
  color: #0f172a;
}

.badge {
  padding: 0.25rem 0.75rem;
  border-radius: 9999px;
  font-size: 0.875rem;
  font-weight: 500;
}

.badge.success {
  background: #dcfce7;
  color: #166534;
}

.badge.warning {
  background: #fef3c7;
  color: #92400e;
}

.badge.danger {
  background: #fee2e2;
  color: #991b1b;
}

.positive-change {
  color: #16a34a;
  font-weight: 600;
}

.negative-change {
  color: #dc2626;
  font-weight: 600;
}

.loading {
  text-align: center;
  padding: 3rem;
  color: #64748b;
}

.error {
  background: #fee2e2;
  color: #991b1b;
  padding: 1rem;
  border-radius: 8px;
  margin: 1rem 0;
}
</style>
