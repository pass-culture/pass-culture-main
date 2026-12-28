import cn from 'classnames'
import { format } from 'date-fns'
import { useId, useState } from 'react'

import {
  SettlementDisplayedStatus,
  type SettlementResponseModel,
} from '@/apiClient/v1'
import { useAnalytics } from '@/app/App/analytics/firebase'
import { SettlementEvents } from '@/commons/core/FirebaseEvents/constants'
import { useAppSelector } from '@/commons/hooks/useAppSelector'
import {
  TABLET_MEDIA_QUERY,
  useMediaQuery,
} from '@/commons/hooks/useMediaQuery'
import { ensureSelectedAdminOfferer } from '@/commons/store/user/selectors'
import {
  convertEuroToPacificFranc,
  formatPacificFranc,
} from '@/commons/utils/convertEuroToPacificFranc'
import { FORMAT_DD_MM_YYYY } from '@/commons/utils/date'
import { formatPrice } from '@/commons/utils/formatPrice'
import { pluralizeFr } from '@/commons/utils/pluralize'
import { Button } from '@/design-system/Button/Button'
import {
  ButtonColor,
  ButtonSize,
  ButtonVariant,
  IconPositionEnum,
} from '@/design-system/Button/types'
import { Tag } from '@/design-system/Tag/Tag'
import fullDownIcon from '@/icons/full-down.svg'
import fullNextIcon from '@/icons/full-next.svg'
import fullUpIcon from '@/icons/full-up.svg'
import strokeInstitutionIcon from '@/icons/stroke-institution.svg'
import strokeRepaymentIcon from '@/icons/stroke-repayment.svg'
import { InvoiceDownloadActionsBar } from '@/pages/Reimbursements/ReimbursementsInvoices/InvoiceTable/InvoiceDownloadActionsBar'
import { type Column, Table, TableVariant } from '@/ui-kit/Table/Table'

import { SettlementRowInvoicesModal } from '../SettlementRowInvoicesModal/SettlementRowInvoicesModal'
import { SettlementRowInvoicesTable } from '../SettlementRowInvoicesTable/SettlementRowInvoicesTable'
import { SETTLEMENT_STATUS_LABELS } from './constants'
import styles from './SettlementTable.module.scss'

type SettlementTableProps = {
  settlements: SettlementResponseModel[]
  isLoading: boolean
  hasSettlement: boolean
  hasBankAccount: boolean
  onFilterReset: () => void
}

export type ExtendedSettlementResponseModel = SettlementResponseModel & {
  id: number
  isCaledonian: boolean
  invoicesCount: number
}

function getEmptyStateMessage(hasBankAccount: boolean) {
  if (!hasBankAccount) {
    return {
      icon: strokeInstitutionIcon,
      title: 'Aucun compte bancaire rattaché',
      subtitle:
        "Vos virements ne pourront pas être traités tant qu'aucun compte bancaire n'est actif. Rattachez-en un pour débloquer vos remboursements.",
      cta: (
        <Button
          as="router-link"
          to="/administration/gestion-financiere/informations-bancaires"
          label="Rattacher un compte bancaire"
          variant={ButtonVariant.TERTIARY}
          color={ButtonColor.NEUTRAL}
          icon={fullNextIcon}
          iconPosition={IconPositionEnum.RIGHT}
        />
      ),
    }
  }
  return {
    icon: strokeRepaymentIcon,
    title: 'Aucun virement pour le moment',
    subtitle:
      "Ici, vous retrouverez vos virements une fois qu'ils sont émis. En attendant, vous pouvez consulter vos justificatifs.",
    cta: (
      <Button
        as="router-link"
        to="/administration/gestion-financiere/justificatifs"
        label="Voir mes justificatifs"
        variant={ButtonVariant.TERTIARY}
        color={ButtonColor.NEUTRAL}
        icon={fullNextIcon}
        iconPosition={IconPositionEnum.RIGHT}
      />
    ),
  }
}

const getSettlementDateLabel = (settlement: ExtendedSettlementResponseModel) =>
  settlement.date ? format(new Date(settlement.date), FORMAT_DD_MM_YYYY) : '-'

const getResolvedByLabel = (settlement: ExtendedSettlementResponseModel) =>
  settlement.resolvedBy.length > 0
    ? `Voir ${settlement.resolvedBy.join(', ')}`
    : null

export const SettlementTable = ({
  settlements,
  isLoading,
  hasSettlement,
  hasBankAccount,
  onFilterReset,
}: SettlementTableProps): JSX.Element => {
  const selectedAdminOfferer = useAppSelector(ensureSelectedAdminOfferer)
  const [checkedSettlements, setCheckedSettlements] = useState<
    ExtendedSettlementResponseModel[]
  >([])
  const isTabletOrSmaller = useMediaQuery(TABLET_MEDIA_QUERY)
  const [rowInvoicesToDisplay, setRowInvoicesToDisplay] =
    useState<ExtendedSettlementResponseModel | null>(null)

  const { logEvent } = useAnalytics()
  const invoicesIdPrefix = useId()
  const getInvoicesId = (row: ExtendedSettlementResponseModel) =>
    `${invoicesIdPrefix}-invoices-${row.id}`

  function toggleRowToDisplay(row: ExtendedSettlementResponseModel) {
    // do not send a log when we close the currently displayed row
    if (rowInvoicesToDisplay?.id !== row.id) {
      logEvent(SettlementEvents.CLICKED_SETTLEMENT_ACCORDION, {
        settlementId: row.id,
        invoicesCount: row.invoicesCount,
      })
    }

    setRowInvoicesToDisplay((currentDisplayedRow) =>
      currentDisplayedRow?.id === row.id ? null : row
    )
  }

  const columns: Column<ExtendedSettlementResponseModel>[] = [
    {
      id: 'label',
      label: 'N° de virement',
      sortable: true,
      ordererField: 'label',
      render: (settlement) => (
        <p className={styles['cell-label']}>{settlement.label ?? '-'}</p>
      ),
    },
    {
      id: 'date',
      label: "Date d'émission",
      sortable: true,
      ordererField: 'date',
      render: (settlement) => (
        <p className={styles['cell-date']}>
          {getSettlementDateLabel(settlement)}
        </p>
      ),
    },
    {
      id: 'bankAccount',
      label: 'Compte bancaire',
      sortable: true,
      ordererField: 'bankAccount',
      render: (settlement) => (
        <p className={styles['cell-bank-account']}>{settlement.bankAccount}</p>
      ),
    },
    {
      id: 'status',
      label: 'Statut',
      sortable: true,
      ordererField: 'status',
      render: (settlement) => {
        const { label, variant } = SETTLEMENT_STATUS_LABELS[settlement.status]
        return (
          <div className={styles['cell-status']}>
            <Tag label={label} variant={variant} />
          </div>
        )
      },
    },
    {
      id: 'amount',
      label: 'Montant',
      sortable: true,
      ordererField: 'amount',
      render: (settlement: ExtendedSettlementResponseModel) => (
        <p
          className={cn(styles['cell-amount'], {
            [styles['negative-amount']]: settlement.amount < 0,
            [styles['positive-amount']]: settlement.amount > 0,
          })}
        >
          {settlement.isCaledonian
            ? formatPacificFranc(convertEuroToPacificFranc(settlement.amount), {
                signDisplay: 'always',
              })
            : formatPrice(settlement.amount, { signDisplay: 'always' })}
        </p>
      ),
    },
    {
      id: 'invoicesCount',
      label: 'Justificatifs',
      sortable: true,
      ordererField: 'invoicesCount',
      render: (settlement) =>
        settlement.status === SettlementDisplayedStatus.EXECUTED && (
          <p>{settlement.invoicesCount}</p>
        ),
    },
    {
      id: 'actions',
      label: 'Actions',
      render: (settlement) => {
        // On tablet, the invoices open in a modal instead of an expandable row
        const isExpanded =
          !isTabletOrSmaller && rowInvoicesToDisplay?.id === settlement.id
        const toggleLabel = isExpanded ? 'Voir moins' : 'Voir plus'

        return (
          <div className={styles['cell-actions']}>
            {
              // EXECUTED -> display a button to show the invoices
              settlement.status === SettlementDisplayedStatus.EXECUTED &&
                settlement.invoicesCount > 0 && (
                  <Button
                    label={toggleLabel}
                    // Keeps the visible label first, then identifies the settlement
                    aria-label={`${toggleLabel} : justificatifs du virement ${settlement.label ?? getSettlementDateLabel(settlement)}`}
                    aria-expanded={isTabletOrSmaller ? undefined : isExpanded}
                    aria-controls={
                      isExpanded ? getInvoicesId(settlement) : undefined
                    }
                    variant={ButtonVariant.TERTIARY}
                    size={ButtonSize.SMALL}
                    color={ButtonColor.NEUTRAL}
                    iconPosition={IconPositionEnum.RIGHT}
                    icon={isExpanded ? fullUpIcon : fullDownIcon}
                    onClick={() => toggleRowToDisplay(settlement)}
                  />
                )
            }

            {
              // REJECTED -> link to the bank accounts tab
              settlement.status ===
                SettlementDisplayedStatus.REJECTED_UNRESOLVED && (
                <Button
                  as="router-link"
                  variant={ButtonVariant.PRIMARY}
                  to="/administration/gestion-financiere/informations-bancaires"
                  label="Remplacer le compte"
                  size={ButtonSize.SMALL}
                  onClick={() =>
                    logEvent(
                      SettlementEvents.CLICKED_EDIT_BANK_ACCOUNT_AFTER_REJECT,
                      { settlementId: settlement.id }
                    )
                  }
                />
              )
            }

            {
              // REJECTED_PROCESSED
              settlement.status ===
                SettlementDisplayedStatus.REJECTED_PROCESSED && (
                <p className={styles['cell-rejected']}>
                  En attente de réémission
                </p>
              )
            }

            {
              // REJECTED_SOLVED
              settlement.status ===
                SettlementDisplayedStatus.REJECTED_SOLVED && (
                <p className={styles['cell-rejected']}>
                  {getResolvedByLabel(settlement)}
                </p>
              )
            }
          </div>
        )
      },
      header: (
        <p className={cn(styles['cell-header'], styles['cell-actions'])}>
          Actions
        </p>
      ),
    },
  ]

  const getInvoiceTable = (row: ExtendedSettlementResponseModel) => {
    if (rowInvoicesToDisplay?.id !== row.id || isTabletOrSmaller) {
      return null
    }
    return {
      content: (
        <div id={getInvoicesId(row)}>
          <SettlementRowInvoicesTable
            invoices={rowInvoicesToDisplay?.invoices || []}
          />
        </div>
      ),
      headerId: 'actions',
      rawDisplay: true,
    }
  }

  const isSettlementSelectable = (row: ExtendedSettlementResponseModel) =>
    row.status === SettlementDisplayedStatus.EXECUTED && row.invoicesCount > 0

  const invoicesToDownload = checkedSettlements.flatMap((s) =>
    s.invoices.map((i) => i.reference)
  )

  const bulkActionsDescrition = `${checkedSettlements.length} ${pluralizeFr(checkedSettlements.length, 'virement sélectionné', 'virements sélectionnés')}`

  return (
    <Table
      title="Virements"
      a11ySummary="Chaque ligne correspond à un virement. Les colonnes présentent son numéro, sa date d’émission, son compte bancaire, son statut, son montant et son nombre de justificatifs. Le bouton « Voir plus » affiche les justificatifs dans un tableau sous la ligne."
      columns={columns}
      data={settlements.map((s) => ({
        ...s,
        isCaledonian: selectedAdminOfferer.isCaledonian,
        invoicesCount: s.invoices.length,
      }))}
      selectable={true}
      getRowSelectionDateTime={getSettlementDateLabel}
      onSelectionChange={setCheckedSettlements}
      isRowSelectable={isSettlementSelectable}
      isLoading={isLoading}
      variant={TableVariant.COLLAPSE}
      noResult={{
        message: 'Aucun virement ne correspond à votre recherche',
        subtitle: 'Essayez de modifier vos critères de recherche.',
        resetMessage: 'Réinitialiser les filtres',
        onFilterReset,
      }}
      noData={{
        hasNoData: !hasSettlement,
        message: getEmptyStateMessage(hasBankAccount),
      }}
      getFullRow={getInvoiceTable}
    >
      {isTabletOrSmaller && (
        <SettlementRowInvoicesModal
          isOpen={!!rowInvoicesToDisplay?.id}
          onClose={() => setRowInvoicesToDisplay(null)}
          settlementRow={rowInvoicesToDisplay}
        />
      )}
      <InvoiceDownloadActionsBar
        invoiceReferences={invoicesToDownload}
        description={bulkActionsDescrition}
      />
    </Table>
  )
}
