import { withFeature } from '@/lib/appConfig';
import { withAccess } from '@/components/RequireAccess';
import { AllotmentScreen } from '@/components/Admission';

export default withAccess(withFeature('allotment_advisor', AllotmentScreen));
