export default async function Home({
	params,
}: {
	params: Promise<{ locale: string }>;
}) {
	const portuguese = (await params).locale === "pt-BR";
	return (
		<main>
			<h1>Masteradin</h1>
			<p>
				{portuguese
					? "Auditorias ainda não disponíveis."
					: "Audits are not available yet."}
			</p>
			<a
				href={portuguese ? "/en" : "/pt-BR"}
				lang={portuguese ? "en" : "pt-BR"}
			>
				{portuguese ? "English" : "Português"}
			</a>
		</main>
	);
}
