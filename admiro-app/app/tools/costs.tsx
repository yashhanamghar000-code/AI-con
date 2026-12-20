import { withFeature } from '@/lib/appConfig';
import { withAccess } from '@/components/RequireAccess';
import { CostScreen } from '@/components/Planner';

export default withAccess(withFeature('cost_calculator', CostScreen));
