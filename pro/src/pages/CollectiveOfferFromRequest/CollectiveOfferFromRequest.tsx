import { useNavigate, useParams } from 'react-router'
import useSWR from 'swr'

import { api } from '@/apiClient/api'
import { useAnalytics } from '@/app/App/analytics/firebase'
import { FullLayout } from '@/app/App/layouts/FullLayout/FullLayout'
import {
  GET_COLLECTIVE_OFFER_TEMPLATE_QUERY_KEY,
  GET_COLLECTIVE_REQUEST_INFORMATIONS_QUERY_KEY,
} from '@/commons/config/swrQueryKeys'
import { Events } from '@/commons/core/FirebaseEvents/constants'
import { createOfferFromTemplate } from '@/commons/core/OfferEducational/utils/createOfferFromTemplate'
import { useActiveFeature } from '@/commons/hooks/useActiveFeature'
import { useAppSelector } from '@/commons/hooks/useAppSelector'
import { useSnackBar } from '@/commons/hooks/useSnackBar'
import { ensureSelectedPartnerVenue } from '@/commons/store/user/selectors'
import { getDateToFrenchText } from '@/commons/utils/date'
import { formatPhoneNumber } from '@/commons/utils/formatPhoneNumber'
import { ActionsBarSticky } from '@/components/ActionsBarSticky/ActionsBarSticky'
import { Button } from '@/design-system/Button/Button'
import { Spinner } from '@/ui-kit/Spinner/Spinner'
import { SummaryDescriptionList } from '@/ui-kit/SummaryLayout/SummaryDescriptionList'
import { SummarySection } from '@/ui-kit/SummaryLayout/SummarySection'

import styles from './CollectiveOfferFromRequest.module.scss'

export const CollectiveOfferFromRequest = (): JSX.Element => {
  const navigate = useNavigate()
  const snackBar = useSnackBar()
  const { logEvent } = useAnalytics()

  const isMarseilleActive = useActiveFeature('ENABLE_MARSEILLE')

  const { offerId, requestId } = useParams<{
    offerId: string
    requestId: string
  }>()

  const selectedPartnerVenue = useAppSelector(ensureSelectedPartnerVenue)

  const { data: offerTemplate } = useSWR(
    () => (offerId ? [GET_COLLECTIVE_OFFER_TEMPLATE_QUERY_KEY, offerId] : null),
    ([, offerIdParams]) =>
      api.getCollectiveOfferTemplate({
        path: { offer_id: Number(offerIdParams) },
      })
  )

  const { isLoading, data: informations } = useSWR(
    () =>
      requestId
        ? [GET_COLLECTIVE_REQUEST_INFORMATIONS_QUERY_KEY, requestId]
        : null,
    ([, id]) =>
      api.getCollectiveOfferRequest({ path: { request_id: Number(id) } })
  )

  const handleButtonClick = async () => {
    logEvent(Events.CLICKED_CREATE_OFFER_FROM_REQUEST, {
      requestId,
      offerType: 'collective',
      templateOfferId: offerId,
    })
    await createOfferFromTemplate(
      navigate,
      snackBar,
      Number(offerId),
      selectedPartnerVenue,
      requestId,
      isMarseilleActive
    )
  }

  const isNotReady = isLoading || !informations

  return (
    <FullLayout
      showConnectedAs
      headerPropsOverride={{ showBackToPartnerSpaceButton: true }}
    >
      <div className={styles['container']}>
        <h1 className={styles['title']}>Récapitulatif de la demande</h1>
        {isNotReady ? (
          <Spinner />
        ) : (
          <>
            <p className={styles['eac-section']}>
              Vous avez reçu une demande de création d’offres de la part d’un
              établissement scolaire. Vous pouvez créer une offre à partir des
              informations saisies par l’enseignant. Toutes les informations
              sont modifiables.
              <br /> L’offre sera visible par l’enseignant sur ADAGE.
            </p>
            <SummarySection title="Détails de la demande">
              <div className={styles['eac-section']}>
                <SummaryDescriptionList
                  descriptions={[
                    {
                      title: 'Demande reçue le',
                      text: informations.dateCreated
                        ? getDateToFrenchText(informations.dateCreated)
                        : '-',
                    },
                    {
                      title: 'Offre concernée',
                      text: offerTemplate?.name,
                    },
                  ]}
                />
              </div>

              <div className={styles['eac-section']}>
                <SummaryDescriptionList
                  descriptions={[
                    {
                      title: 'Etablissement scolaire',
                      isBlock: true,
                      text: (
                        <p className={styles['institution-address']}>
                          {`${informations.institution.institutionType} ${informations.institution.name}`.trim()}
                          <br />
                          {`${informations.institution.postalCode} ${informations.institution.city}`}
                        </p>
                      ),
                    },
                    {
                      title: "Prénom et nom de l'enseignant",
                      text: `${informations.redactor.firstName} ${informations.redactor.lastName}`,
                    },
                    {
                      title: 'Téléphone',
                      text: formatPhoneNumber(informations.phoneNumber) || '-',
                    },
                    {
                      title: 'Email',
                      text: informations.redactor.email,
                    },
                  ]}
                />
              </div>

              <SummaryDescriptionList
                descriptions={[
                  {
                    title: "Nombre d'élèves",
                    text: informations.totalStudents ?? '-',
                  },
                  {
                    title: "Nombre d'accompagnateurs",
                    text: informations.totalTeachers ?? '-',
                  },
                  {
                    title: 'Date souhaitée',
                    text: informations.requestedDate
                      ? getDateToFrenchText(informations.requestedDate)
                      : '-',
                  },
                  {
                    title: 'Descriptif de la demande',
                    text: informations.comment,
                  },
                ]}
              />
            </SummarySection>
            <ActionsBarSticky>
              <ActionsBarSticky.Right>
                <Button
                  onClick={() => void handleButtonClick()}
                  label="Créer l’offre pour l’enseignant"
                />
              </ActionsBarSticky.Right>
            </ActionsBarSticky>
          </>
        )}
      </div>
    </FullLayout>
  )
}

// Lazy-loaded by react-router
// ts-unused-exports:disable-next-line
export const Component = CollectiveOfferFromRequest
