import { withFeature } from '@/lib/appConfig';
import { withAccess } from '@/components/RequireAccess';
import { OptionFormScreen } from '@/components/Admission';

export default withAccess(withFeature('option_form', OptionFormScreen));
