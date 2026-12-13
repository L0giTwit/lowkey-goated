import { util } from '@aws-appsync/utils';

export function request(ctx) {
  const userUniversity = ctx.identity?.claims?.['custom:university_id'];
  if (!userUniversity || userUniversity !== ctx.args.universityId) {
    util.unauthorized();
  }
  return { payload: null };
}

export function response(ctx) {
  return null;
}
