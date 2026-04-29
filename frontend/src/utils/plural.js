export function pluralizeRu(count, one, few, many) {
	const absCount = Math.abs(Number(count));
	const mod100 = absCount % 100;
	const mod10 = absCount % 10;

	if (mod100 >= 11 && mod100 <= 14) return many;
	if (mod10 === 1) return one;
	if (mod10 >= 2 && mod10 <= 4) return few;
	return many;
}


export function formatCountRu(count, one, few, many) {
	return `${count} ${pluralizeRu(count, one, few, many)}`;
}
