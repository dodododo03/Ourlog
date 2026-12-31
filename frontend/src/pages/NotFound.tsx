import { Link } from "wouter";
import { CardPage } from "@/components/Shared";

export default function NotFound() {
  return (
    <CardPage>
      <h1>없는 페이지예요.</h1>
      <p className="invite-description">주소가 바뀌었거나 잘못 입력됐을 수 있어요.</p>
      <div className="card-links"><Link href="/">홈으로 돌아가기</Link></div>
    </CardPage>
  );
}
