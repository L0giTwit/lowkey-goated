import { util } from '@aws-appsync/utils';

export function request(ctx) {
  const sub = ctx.identity?.sub;
  if (!sub) {
    util.unauthorized();
  }
  return {
    operation: 'GetItem',
    key: util.dynamodb.toMapValues({
      PK: `GROUP#${ctx.args.groupId}`,
      SK: `MEMBER#${sub}`,
    }),
  };
}

export function response(ctx) {
  if (!ctx.result) {
    util.unauthorized();
  }
  return null;
}
